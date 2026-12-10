# Object-oriented programming concepts

Where each concept is used, what it looks like, and why it is there. Paths are
relative to `backend/foodbridge`. Run `python -m foodbridge showcase` to watch
them work.

## Classes, objects, `__init__` and `self`

**Where:** `User`, `FoodDonation`, `FoodRequest`, `DonationManager`
(`domain/`).

```python
class DonationManager:
    def __init__(self, clock: Clock, *, users=(), donations=(), requests=()) -> None:
        self._clock = clock
        self._users: dict[str, User] = {}
```

**Why:** each real thing (a donor, a donation, a request) is an object holding its
own state; `self` is the particular object a method works on.

## Encapsulation: public, protected, private

**Where:** `User` (`domain/users.py`).

```python
self.name = name                       # public, through a property
self._email = self.normalize_email(email)   # protected by convention
self.__password_hash = password_hash   # private (name-mangled)
```

Other code can only call `verify_password()` and `change_password()`.

**Why:** the password hash must not be read or overwritten from outside, and a
donation's status must only change through the rules.

## Properties, getters and setters

**Where:** `User.name`, `User.contact`, `Donor.donor_type`,
`FoodDonation.available_quantity`.

```python
@property
def name(self) -> str:
    return self._name

@name.setter
def name(self, value: str) -> None:
    self._name = self.clean_name(value)   # validation cannot be skipped
```

Read-only properties such as `available_quantity` are calculated from the
requests, so they can never be out of date.

## Abstraction

**Where:** `Entity` (`domain/base.py`), `Clock` (`domain/clock.py`),
`StorageBackend` (`storage/base.py`).

```python
class Entity(ABC):
    @abstractmethod
    def describe(self) -> str: ...
```

**Why:** `Entity()` or `User()` on its own is meaningless. Abstract methods force
every concrete class to provide the behaviour. `StorageBackend` lets the rest of
the program ignore whether data is in a file or a database.

## Inheritance

| Kind | Example | Why |
| --- | --- | --- |
| Single | `Donor(User)` | A donor is a user with a donor type |
| Hierarchical | `Donor`, `Charity`, `Administrator` all extend `User` | Shared login and profile logic, written once |
| Multilevel | `Donor → User → Entity`; `DuplicateEmailError → ConflictError → FoodBridgeError` | Each level adds one idea |
| Multiple (hybrid) | `FoodDonation(TimelineMixin, Entity)`, `FoodRequest(TimelineMixin, Entity)` | Both have an identity **and** a history; users do not need a history |

## Method overriding, `super()` and the MRO

**Where:** `Donor.to_record`, `Entity.__init__`, `TimelineMixin.__init__`.

```python
def to_record(self) -> dict[str, Any]:
    record = super().to_record()          # extend the parent's work
    record["donor_type"] = self.donor_type.value
    return record
```

With multiple inheritance, each `__init__` calls `super().__init__(**kwargs)`, so
Python's method resolution order initialises every parent exactly once.

## Polymorphism

**Where:** `User.build_dashboard`, called by `ReportGenerator.dashboard_for`.

```python
class Donor(User):
    def build_dashboard(self, reports):
        return reports.donor_dashboard(self)

class Charity(User):
    def build_dashboard(self, reports):
        return reports.charity_dashboard(self)
```

**Why:** the caller says `user.build_dashboard(reports)` without any
`if role == ...` chain. `describe()` and the storage backends work the same way.

## Composition and object references

**Where:** `User` has a `ContactInfo`; `FoodDonation` has a `FoodItem`;
`ServiceContainer` is composed of services.

```python
donation.donor is donor      # True: the donation holds the object itself
```

**Why:** "has-a" relationships. A food item is part of a donation, not a kind of
donation. A request keeps a `DonationSnapshot` so its history still reads
correctly if the donation is later deleted.

## Class variables and constants

**Where:** `FoodDonation.MAX_QUANTITY`, `Donor.ID_PREFIX`,
`FoodRequest.TRANSITIONS`, `User._registry`.

```python
TRANSITIONS: ClassVar[Mapping[RequestStatus, frozenset[RequestStatus]]] = MappingProxyType({
    RequestStatus.PENDING: frozenset({RequestStatus.APPROVED, RequestStatus.REJECTED}),
    RequestStatus.APPROVED: frozenset({RequestStatus.COMPLETED}),
    ...
})
```

**Why:** values that belong to the class as a whole, in one place. The transition
table is read-only, so no object can change the rules.

## Static methods and class methods

| Method | Kind | Why |
| --- | --- | --- |
| `User.normalize_email`, `FoodDonation.validate_quantity` | `@staticmethod` | Needs no object or class state |
| `Entity.generate_id` | `@classmethod` | Uses the calling class's `ID_PREFIX` |
| `User.from_record` | `@classmethod` (factory) | Builds the right subclass from stored data |
| `FoodItem.of` | `@classmethod` | Alternative constructor from form strings |

`User.__init_subclass__` registers each subclass by role, so adding a role does
not require editing the factory.

## Custom exceptions

**Where:** `domain/exceptions.py`.

```python
try:
    manager.submit_request(charity, donation.id, 6)
except ConflictError as error:     # also catches InsufficientQuantityError
    print(error.message)
```

**Why:** callers can react to a precise failure or to a whole family. The API maps
each type to an HTTP status in one place.

## Identity (`is`) and equality (`==`)

**Where:** `Entity.__eq__` and `__hash__`.

```python
copy = User.from_record(donor.to_record())
copy == donor    # True  - same stored entity
copy is donor    # False - two objects in memory
```

**Why:** data loaded twice must still compare as the same user. `is` is used for
`None` and enum members.

## Collections

| Type | Example | Why |
| --- | --- | --- |
| `list` | `TimelineMixin._timeline` | Ordered, grows over time |
| `tuple` | `donation.timeline`, `manager.all_users` | Read-only view for callers |
| `dict` | `DonationManager._users` | Fast lookup by id |
| `set` / `frozenset` | `User.PERMISSIONS` | Membership tests, no duplicates, immutable |

## Lambdas, loops and conditionals

```python
DONATION_SORTS = {
    "newest": (lambda d: d.created_at, True),
    "expiry": (lambda d: (d.expiry_date, d.created_at), False),
    "quantity": (lambda d: d.available_quantity, True),
    "name": (lambda d: d.food_name.casefold(), False),
}
```

Small sort keys chosen by name. `compute_status` shows the conditional logic of a
donation's life cycle; loading in `DonationManager.__init__` shows plain loops.

## Default arguments and `*args`

```python
def submit_request(self, charity, donation_id, quantity, note: str = ""): ...
manager.find_donations()                              # every status
manager.find_donations(DonationStatus.AVAILABLE,
                       DonationStatus.PARTIALLY_REQUESTED)   # any of these
def __init__(self, *args, donor_type=DonorType.INDIVIDUAL, **kwargs): ...
```

**Why:** optional inputs stay optional, and subclasses pass the parent's
arguments through unchanged.

## Advanced topics (used sparingly)

**`__new__`** — `LabeledEnum.__new__` (`domain/enums.py`) gives each enum member a
stored value and a display label. `__new__` is needed because strings are
immutable and must be set at creation.

**Context managers** — `UnitOfWork.write()` saves only if the `with` block
succeeds.

**Object lifecycle and garbage collection** — the application relies on Python's
automatic memory management; no `__del__` is needed. The showcase demonstrates it
with a `weakref`: after the last reference is deleted, the object is collected.

**Frozen dataclasses** — `FoodItem`, `ContactInfo`, `TimelineEvent` are value
objects that cannot be changed after creation.
