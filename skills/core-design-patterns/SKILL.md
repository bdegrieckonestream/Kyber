---
name: core-design-patterns
description: Apply software design patterns for extensibility and maintainability. Use when designing subsystems, packages, modules, or during the latter stages of refactoring.
metadata:
  kyber-version: "1"
  origin: onestream-developer
  upstream-repo: https://github.com/DataSenseSoftware/onestream-developer
  upstream-path: .claude/skills/core-design-patterns
  upstream-commit: b4c5cc92d96ad04d9e747d1e8762357048a985bc
---

# Design Patterns

**Always think in patterns.** When writing code, identify which pattern applies and communicate it.

Reference patterns from:
- "Head First Design Patterns" - GoF patterns in accessible form
- "Righting Software" by Juval Lowy - System design and volatility-based decomposition

## Volatility-Based Decomposition

Before applying patterns, identify **what changes** vs **what stays stable**:

| Volatility Type | Example | Encapsulation Strategy |
|-----------------|---------|------------------------|
| **Data Source** | SQL Server, NoSQL, Files, APIs | Repository + Strategy |
| **Algorithm** | Serialization formats, validation rules | Strategy |
| **Lifecycle Events** | Before/after execution, on error | Observer/Hooks |
| **Object Creation** | Different implementations per context | Abstract Factory |
| **Output Format** | JSON, XML, CSV, Parquet | Strategy + Factory |
| **External Systems** | APIs, services that may change | Adapter + Interface |

## Application Steps

1. **Identify volatility axes** - What requirements/dependencies/algorithms might change?
2. **Map volatility to patterns** - Data access → Repository, Algorithm → Strategy, etc.
3. **Extract interfaces at seams** - Create `I<Name>` interface for volatile components
4. **Apply composition over inheritance** - Inject dependencies, favor "has-a" over "is-a"
5. **Create extension points** - Hook interfaces, plugin registries, factory interfaces
6. **Verify Open/Closed Principle** - New behavior without modifying existing code
7. **Document the extension mechanism** - Name the pattern explicitly in docstrings

## Pattern Recognition Table

| Pattern | Where Used | When to Apply |
|---------|------------|---------------|
| **Abstract Factory** | `adapters/factories/` | Creating families of related objects |
| **Factory Method** | `create_reader()`, `create_writer()` | Class can't anticipate which class to instantiate |
| **Strategy** | IO factories, execution types | Interchangeable algorithms at runtime |
| **Repository** | `adapters/repositories/` | Abstracting data access, returning domain objects |
| **Unit of Work** | `adapters/uow/` | Managing transactional boundaries |
| **Observer/Template** | Hook system (`before_*`, `after_*`) | Lifecycle event notifications |
| **Decorator** | Wrapping objects sharing same interface | Adding behavior without modifying class |
| **Adapter** | ORM to Domain mapping, DTO conversion | Making incompatible interfaces work together |
| **Composite** | `HookCollection` | Treating individuals and collections uniformly |
| **Builder** | `PathBuilder`, complex construction | Step-by-step construction |
| **Dependency Injection** | Constructor injection, service layer | Inverting control for testability |

## Speaking the Pattern Language

When implementing or discussing code:

1. **Name the pattern explicitly**: "This is a Strategy pattern for artifact serialization"
2. **Explain the extensibility point**: "New serializers can be added by implementing `IArtifactIOFactory`"
3. **Reference the volatility**: "Storage type is volatile, so we inject it"

## Pattern Implementation Examples

See [EXAMPLES.md](EXAMPLES.md) for detailed code examples of each pattern.
