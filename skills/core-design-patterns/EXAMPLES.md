# Design Pattern Examples

## Strategy Pattern (IO Factories)

```python
class IArtifactIOFactory(ABC):
    @abstractmethod
    def is_applicable(self, data: Any) -> bool: ...

    @abstractmethod
    def create_reader(self) -> IArtifactReader: ...

    @abstractmethod
    def create_writer(self) -> IArtifactWriter: ...
```

## Repository Pattern

```python
class IMyAgRepository(ABC):
    @abstractmethod
    def insert(self, metadata: ExecutionMetadata) -> str: ...

    @abstractmethod
    def get(self, identifier: str) -> ExecutionMetadata | None: ...

    @abstractmethod
    def update(self, metadata: ExecutionMetadata): ...
```

## Unit of Work Pattern

```python
class IOrdersUnitOfWork(ABC):
    orders_repo: IOrdersRepository
    packages_repo: IPackagesRepository

    def __enter__(self) -> Self: ...
    def __exit__(self, *args): self.rollback()

    @abstractmethod
    def commit(self): ...

    @abstractmethod
    def rollback(self): ...
```

## Observer/Hook Pattern

```python
class IBeforeMethodExecutionHook(IHook):
    @abstractmethod
    def before_method_execution(self, ...): ...

class IAfterMethodExecutionHook(IHook):
    @abstractmethod
    def after_method_execution(self, ...): ...
```

## Decorator Pattern

```python
class IOrdersService(ABC):
    @abstractmethod
    def place_order(self, order_id: str) -> None: ...


class OrdersService(IOrdersService):
    def place_order(self, order_id: str) -> None:
        print(f"Placed order {order_id}")


class LoggingOrdersServiceDecorator(IOrdersService):
    def __init__(self, inner: IOrdersService) -> None:
        self._inner = inner

    def place_order(self, order_id: str) -> None:
        print(f"[log] place_order({order_id})")
        self._inner.place_order(order_id)
```

## Extensibility Mindset

Every class, interface, and module should be designed with the assumption that it will be extended, wrapped, or replaced:

- Create interfaces for anything that might have multiple implementations
- Use composition over inheritance
- Design for Open/Closed Principle - open for extension, closed for modification
- Think about what "seams" exist where new behavior can be plugged in
