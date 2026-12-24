# PerformanceProfiler

C++17 project for measuring function-level execution behavior through manual instrumentation. The test program reproduces the reference workload used in the Software Performance Evaluation assignment.

## Requirements

- Visual Studio Community with Desktop development with C++ installed.
- A Windows SDK and compatible MSVC toolset (the solution targets v145).
- Python 3, only for the optional input generation, verification, and visualization scripts.

## Project structure

```text
PerformanceProfiler/
├── main.cpp                         # Test workload and input validation
├── Profiler.h / Profiler.cpp        # Manual instrumentation library
├── input.txt                        # Default workload parameters (99 49 49 6 5)
├── PerformanceProfiler.sln/.vcxproj # Visual Studio solution & project (v145, C++17, x64)
├── generate_input.py                # Preset, custom, or seeded random input generator
├── verify_profile.py                # Output invariant checker (stdlib only)
├── visualize_profile.py             # Calling context tree & standalone HTML chart report
├── SampleOutput/                    # Reference output files for the default workload
└── docs/report/                     # Project report (LaTeX source, figures, and PDF)
```

## Build and run

1. Open `PerformanceProfiler.sln`.
2. Select Release and x64 in the Visual Studio toolbar.
3. Build with Ctrl+Shift+B.
4. Confirm that `input.txt` contains the desired workload.
5. Run without debugging with Ctrl+F5. The console displays the working directory, workload checksum and output file names.

## Input format

The five integers in `input.txt` are the number of direct square/cube pairs, additional square calls, f1 iterations, initial iterations that skip f2, and repetitions inside f1/f2.

```text
99 49 49 6 5
```

The first four values must be integers from 0 to 1000. The last value must be between 1 and 100. Inputs can be edited directly or generated with `generate_input.py`:

```powershell
python generate_input.py --preset default
python generate_input.py --preset small --out small_input.txt
python generate_input.py --random --seed 42
python generate_input.py --values 10 5 8 2 3
```

## Output

| File | Content |
|---|---|
| path_profiles.txt | Root-to-leaf calling paths and frequencies |
| event_log.txt | Function start/end, caller and relative time in nanoseconds |
| call_counts.txt | Direct caller–callee frequencies |
| timings.txt | Calls and accumulated inclusive/exclusive durations in nanoseconds |

Output files are written in the working directory. Reference files for the default workload are in `SampleOutput/`. The default checksum is 24906710, and the output should contain six paths, 1,475 calls and 2,950 events. Timing values vary across runs.

## Verify results

From the project root, with the default input restored, verify the reference outputs:

```powershell
python verify_profile.py SampleOutput --input input.txt
```

To verify newly generated files in the project root:

```powershell
python verify_profile.py . --input input.txt
```

Expected baseline verification:

```text
PASS: 6 paths, 1475 calls, 2950 events.
```

For a smaller test, set the input to `1 0 2 1 1`, run the profiler, then run the verification script against the new output. Expect 6 paths, 13 calls, 26 events and a checksum of 9. Restore the default input before verifying SampleOutput again.

## Visualize results

Generate a text summary, calling context tree, and standalone HTML chart report (using the Python standard library only):

```powershell
python visualize_profile.py SampleOutput --out profile_report.html
```

Open `profile_report.html` in a browser to view the path-frequency bar chart, inclusive vs. exclusive timing chart, direct call table, and calling context tree.

## Implementation notes

Add `enterFunction(__func__)` at the start of an instrumented function and `exitFunction()` before returning. Call `saveProfile()` after all measured functions have exited. A call stack reconstructs calling context. Inclusive time includes nested calls and exclusive time subtracts immediate child durations.

The implementation assumes balanced instrumentation and single-threaded execution. Profiling adds overhead, so measured times represent the instrumented workload.
