"""The five experiment configurations -- baseline, rag, personalized_lite,
personalized, full_copilot (docs/configuration_spec.md).

`registry.execute` runs any of them and returns an `ExecutionResult`. Each module
also keeps a `run()` that returns the frozen `ExperimentOutput`. baseline, rag
and personalized_lite call a model; personalized and full_copilot do not.
"""
