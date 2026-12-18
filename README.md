# Spec Probe

Spec Probe finds inputs where a formal rule admits several outcomes, admits none, or disagrees with an intended policy. It is an independent research prototype for reviewing specifications before implementation.

## The first benchmark

Run `python3 spec_probe.py` to see an underspecified maximum, then `python3 run_suite.py` to reproduce 20 intentionally flawed examples. Read the [benchmark guide](docs/benchmark.md) or the [illustrated results](docs/Week-One-Results.pdf).

The Python model checks every pair of unsigned bytes and all possible byte results. It does not run the program body or check native proofs. Multiple outcomes may be intentional.
