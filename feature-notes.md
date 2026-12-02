# LoadTailQ — Feature Notes (working understanding)

_Living document, updated each iteration. Audience: OOO CPU experts._

## 1. One-line summary
Make part of the issue queue (IQ) simpler: its entries take wakeups **only from loads**.
At dispatch, uops that never need an ALU wakeup are steered to these entries first.
The result is a bigger effective IQ without paying for full wakeup on the 1-cycle ALU loop.

## 2. Problem being solved
- Every regular IQ entry has to match tags against **every** producer's broadcast (all ALU ports + all load ports).
- The **1-cycle ALU wakeup→select loop** is the critical timing path. Back-to-back dependent ALU ops need it closed in one cycle.
- Making the IQ bigger makes this loop worse (more entries, more CAM comparators, longer wires, more power).
- So IQ capacity is held back by the ALU wakeup loop.

## 3. Key observation
Many uops have sources that are either:
- **(a) ready on dispatch**: the value is already available when the uop is renamed, or
- **(b) produced by a load.**

Such a uop never waits on an ALU result, so it doesn't need ALU wakeup logic at all.

## 4. Mechanism (as understood)
1. **Rename:** a table maps each ATAG to VFB/ZLC eligibility. A source that meets this condition is marked *ready on dispatch*.
2. **Classification:** a uop is *LoadTailQ-eligible* if **each** source is either ready on dispatch **or** produced by a load uop.
3. **Dispatch steering:** eligible uops go to the **LoadTailQ entries first**. If those are full, they presumably fall back to the regular IQ entries.
4. **LoadTailQ entries:** they compare tags only against the **load wakeup/result buses**, not the ALU buses.
5. **Benefit:** more IQ capacity overall. The new entries add no load to the 1C ALU wakeup network.

## 4a. Dispatch pipeline (D3 = Rename / D4 = Dispatch) — credit accounting
| Stage | What happens |
|---|---|
| **D3 — Rename** | ReadyOnDispatch (ROD) eligibility is **not known yet**. The dispatch-stall check is **conservative**: it assumes no uop is LoadTailQ-eligible. The **Normal credit counter** of the target IQ is incremented, reserving a normal entry. |
| **D4 — Dispatch** | ROD is computed. The final placement is decided: **Normal** or **LoadTailQ** entries. **On LoadTailQ dispatch**, the **normal IQ credit reserved at D3 is released** and a LoadTailQ credit is taken. |
| **IQ dealloc** | When an entry is deallocated, the counter of the matching type (normal or LoadTailQ) is decremented. _(Your sentence was cut off: "…reduce the counters if issueq occ…". To confirm.)_ |

**Front pipeline + dispatch stall:**
- Stages: D1 (Decode) → D2 (Decode) → D3 (Rename) → D4 (Dispatch).
- The credit check at D3 produces `dispatch_stall` (combinational): **`dispatch_stall = AllocBundleCnt + IssueQNormalOcc[q] > 22`**. Here AllocBundleCnt is the number of uops in the allocation bundle (per target IQ?). Because all uops are assumed normal at D3, only the normal counter is checked. It is **sampled in a FF** and only then propagated to D1/D2/D3.
- Why the FF: it takes the counter compare out of the long stall fan-out path to all front stages, which is good for timing.
- Consequence: the stall takes effect one cycle late. To confirm which bundle `dispatch_stall` is computed on: the bundle in D3, or the one coming from D2 that the flopped `dispatch_stall` will hold next cycle? This decides whether any extra skid is needed.

Notes / implications:
- **On LoadTailQ dispatch** at D4 (the uop goes to the LoadTailQ instead of its reserved normal entry), there is never a stall: a normal entry is already reserved and is simply released.
- D4 still needs a **LoadTailQ free-entry check**. If the LoadTailQ is full, the uop stays in its reserved normal entry.
- **Cost of the conservative D3 stall:** when the normal entries are full (22/22), D3 stalls even if the uop *would* have gone to a free LoadTailQ entry. The gain comes indirectly: eligible uops give their normal credits back, so the normal entries fill more slowly.

## 4b. Sizes
| IQ type | # IQs | Normal entries / IQ | LoadTailQ entries / IQ |
|---|---|---|---|
| ALU | 6 | 22 | 10 |
| AGU | 4 | ? | — (no LoadTailQ) |
| STD | 2 | ? | — (no LoadTailQ) |

ALU total: 6 × 22 = **132 normal** + 6 × 10 = **60 LoadTailQ** = 192 entries. LoadTailQ is ~31% of ALU IQ capacity, with no load added to the 1C ALU wakeup network.

## 5. My interpretation / why it is attractive (to validate)
- **Fewer CAM ports per entry:** only the load ports (e.g. 2–3) instead of all ALU and load ports (e.g. 6–10).
- **Timing slack:** load-to-use latency is ≥4–5 cycles, so the load wakeup path is far less timing-critical than the 1C ALU loop. The LoadTailQ wakeup could even be pipelined.
- **Load-tail traffic:** the name suggests the target is the dependency "tail" behind loads: address arithmetic, compares/branches on loaded data, and pointer chasing (a load whose address comes from a load).
- **Separate from the critical ALU chains:** uops waiting on long-latency loads (misses) tend to sit in the IQ the longest. Moving them to cheaper entries frees the expensive entries for ALU chains.

## 5a. Potential future optimizations
- **LoadTailQ in the AGU / STD IssueQs.** Today only the ALU IssueQs have LoadTailQ entries. Address and store-data uops that depend on loads (e.g. pointer chasing) could use them too.
- **Promote cancelled load dependents to the LoadTailQ.** A direct dependent of a load that was issued and then cancelled by the load (load-hit speculation failed) waits again for the load wakeup only. It can be promoted to a LoadTailQ entry instead of holding a normal entry.
- **Promote the dependency chain.** Extend the promotion beyond the direct dependents to the rest of the cancelled load's dependency chain. _(To confirm: how far down the chain, and how it is tracked.)_

## 6. Open questions
### Definitions
- [ ] **ATAG**: architectural register tag, or physical tag?
- [ ] **VFB**: what does it stand for? (Value already in the register file? A forwarding/bypass buffer?)
- [ ] **ZLC**: zero-latency... (move elimination? zero idiom? constant)?
- [ ] What exactly makes an ATAG VFB/ZLC-eligible? Is it "the producer has written back / will be ready by issue time"?

### Classification corner cases
- [ ] Do flags/condition codes count as sources in the eligibility check?
- [ ] Are loads themselves eligible (load→load pointer chasing)? Stores (STA/STD split)?
- [ ] Mixed source: one source from a load, another from an ALU op that is already executing but not yet written back. Not eligible, I assume?
- [ ] Is a uop dependent on a load that was itself eliminated/forwarded (e.g. memory renaming) treated as load-dependent?

### Load speculation
- [ ] Load wakeups are usually speculative (hit assumed). How do LoadTailQ entries handle **cancel/replay** on a miss, bank conflict or other replay?
- [ ] Is the cancel path simpler in LoadTailQ (only load producers to track)?

### Structure / scheduling
- [ ] Size of the LoadTailQ compared with the regular IQ (e.g. 32 + 16?). Unified or per-port schedulers?
- [ ] Does the LoadTailQ issue to all execution ports, or only a subset?
- [ ] **Select:** a separate picker? How does age priority work between LoadTailQ and the regular IQ for the same port?
- [ ] Policy when the LoadTailQ is full: fall back to the regular IQ, or stall?
- [ ] Is the wakeup→select timing for LoadTailQ entries the same as the regular IQ, or relaxed (e.g. +1 cycle)?

### Pipeline / credits (from D3/D4 description)
- [ ] Is IQ selection (which of the 6 ALU IQs) made at D3 and kept at D4, or can D4 also change the IQ?
- [ ] Is the D4 LoadTailQ credit check done against a separate LoadTailCnt per IQ?
- [ ] Dealloc: when does it happen (at issue, or once load-replay can no longer happen)? The dealloc sentence was cut off.
- [ ] How much performance do we lose to the conservative D3 stall? Has a D3 predictor (e.g. "likely eligible") been considered?
- [ ] AGU / STD IQ sizes?
- [ ] AllocBundleCnt: is it the uop count of the whole bundle, or only the uops steered to IQ q? Is it the bundle at D2 or at D3?
- [ ] Does dispatch_stall also hold D4, or does D4 always drain?

### Results / status
- [ ] Implementation stage (perf model / RTL / silicon)?
- [ ] Data: % of uops eligible, IPC gain, area/power/timing savings vs. simply enlarging the IQ?
- [ ] Workloads where it helps most or least?

### Presentation
- [ ] Talk length / number of slides?
- [ ] Format: slide deck artifact, .pptx, or both?
