"""IQAMA microservice chassis.

Shared, versioned infrastructure used by every IQAMA service. It deliberately
contains NO business logic and NO models: each service still owns its domain,
its database and its rules. This mirrors the "microservice chassis" pattern.
"""
