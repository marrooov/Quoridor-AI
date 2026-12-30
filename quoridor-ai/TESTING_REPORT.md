# Quoridor AI – Testing Report

## 1. Introduction

This document presents the testing results of the Quoridor AI project. The purpose of testing is to verify that the game works correctly, that its main features operate as expected, and that the AI system performs reliably.


## 2. Testing Environment

- **Programming Language:** Python
- **Graphics Library:** Pygame CE
- **Testing Framework:** Python unittest
- **Operating System:** Windows
- **Application Type:** Desktop Game


## 3. Automated Testing

The complete automated test suite was executed successfully using:

```bash
python -m unittest discover -s tests -v
```

**Results:**

- Total tests: 245
- Passed tests: 245
- Failed tests: 0
- Errors: 0
- Execution time: 12.310 seconds
- Final result: OK


## 4. Integration and AI Worker Testing

The integration and background-worker tests were executed using:

```bash
python -m unittest tests.test_ai_worker tests.test_app_integration -v
```

**Results:**

- AI Worker tests: 4 passed
- Application Integration tests: 7 passed
- Total: 11 passed
- Failed tests: 0
- Errors: 0
- Final result: OK

These tests verify background AI execution, application integration, game interactions, and safe handling of AI results.


## 5. Manual Testing

The application was also launched and tested manually through its graphical interface.

The project was played manually, and the gameplay was reported to work correctly.

The manual testing checklist is documented separately in `MANUAL_TESTING.md`.


## 6. AI Performance Benchmark

The AI performance benchmark was executed using:

```bash
python -m scripts.benchmark_difficulty
```

The benchmark measured the average and maximum execution time for different AI difficulty levels across several game positions.

| Difficulty | Depth | Position | Average (ms) | Maximum (ms) |
|---|---:|---|---:|---:|
| Easy | 1 | Opening | 5.76 | 20.84 |
| Easy | 1 | Mid-game | 2.56 | 9.18 |
| Easy | 1 | Endgame | 0.50 | 1.80 |
| Medium | 2 | Opening | 52.14 | 253.81 |
| Medium | 2 | Mid-game | 30.31 | 147.20 |
| Medium | 2 | Endgame | 6.49 | 31.73 |
| Hard | 3 | Opening | 356.23 | 1775.74 |
| Hard | 3 | Mid-game | 287.77 | 1435.20 |
| Hard | 3 | Endgame | 49.58 | 247.05 |


## 7. Testing Summary

| Testing Category | Result |
|---|---|
| Full Automated Test Suite | PASS |
| AI Worker Tests | PASS |
| Application Integration Tests | PASS |
| Manual Gameplay | PASS (reported by tester) |
| AI Performance Benchmark | Executed successfully |

## 8. Conclusion

The project successfully passed all 245 automated tests, including the integration and background-worker tests. Manual gameplay was also reported to work correctly, and the AI performance benchmark was completed successfully.

These results indicate that the main game components and AI functionality are working as expected in the tested environment.


**Report:** Quoridor AI Testing Report  
**Related Checklist:** MANUAL_TESTING.md