# Class diagram

Drawn from the code in `backend/foodbridge`. Only the main members are shown.
`#` marks protected and `-` private attributes.

## Domain model

```mermaid
classDiagram
  direction TB

  class Entity {
    <<abstract>>
    +ID_PREFIX$
    #_id
    #_created_at
    +generate_id()$
    +describe()* str
    +__eq__(other)
    +__hash__()
  }

  class TimelineMixin {
    #_timeline: list
    +timeline: tuple
    #_record(at, action, message)
  }

  class User {
    <<abstract>>
    +ROLE$
    +PERMISSIONS$
    +SELF_REGISTRATION$
    -_registry$ dict
    +name
    +email
    +contact: ContactInfo
    -__password_hash
    +can(permission) bool
    +require(permission, action)
    +verify_password(candidate, hasher)
    +change_password(current, new, hasher)
    +from_record(record)$ User
    +build_dashboard(reports)*
  }

  class Donor {
    +donor_type: DonorType
    +describe()
    +build_dashboard(reports)
  }
  class Charity {
    +registration_number
    +describe()
    +build_dashboard(reports)
  }
  class Administrator {
    +describe()
    +build_dashboard(reports)
  }

  class FoodDonation {
    +MIN_QUANTITY$
    +MAX_QUANTITY$
    #_quantity
    #_status: DonationStatus
    +allocated_quantity
    +available_quantity
    +validate_quantity(value)$
    +compute_status(today)
    +ensure_accepts_request(quantity, today)
    +update_details(...)
    +mark_expired(...)
    +refresh_status(at, today)
  }

  class FoodRequest {
    +TRANSITIONS$
    +quantity
    +status: RequestStatus
    +approve(reviewer, at, today)
    +reject(reviewer, reason, at)
    +complete(reviewer, at, today)
    #_ensure_transition(target)
  }

  class FoodItem {
    <<frozen dataclass>>
    +name
    +category: FoodCategory
    +unit: FoodUnit
  }
  class ContactInfo {
    <<frozen dataclass>>
    +phone
    +city
    +address
  }
  class DonationSnapshot {
    <<frozen dataclass>>
    +food_name
    +donor_name
    +of(donation)$
  }
  class TimelineEvent {
    <<frozen dataclass>>
    +at
    +action
    +message
  }

  class DonationManager {
    #_users: dict
    #_donations: dict
    #_requests: dict
    +register_user(role, ...)
    +create_donation(donor, ...)
    +submit_request(charity, donation_id, quantity)
    +approve_request(reviewer, id)
    +find_donations(*statuses)
    +synchronize()
  }

  class ReportGenerator {
    +overview()
    +analytics()
    +dashboard_for(user)
    +export_table(dataset)
  }

  class Clock {
    <<abstract>>
    +now()*
    +today()
  }
  class SystemClock
  class FixedClock {
    +advance(days)
  }

  Entity <|-- User
  User <|-- Donor
  User <|-- Charity
  User <|-- Administrator
  Entity <|-- FoodDonation
  TimelineMixin <|-- FoodDonation
  Entity <|-- FoodRequest
  TimelineMixin <|-- FoodRequest
  Clock <|-- SystemClock
  Clock <|-- FixedClock

  User *-- ContactInfo
  FoodDonation *-- FoodItem
  FoodRequest *-- DonationSnapshot
  TimelineMixin *-- "0..*" TimelineEvent

  Donor "1" <-- "0..*" FoodDonation : donor
  FoodDonation "1" o-- "0..*" FoodRequest : requests
  Charity "1" <-- "0..*" FoodRequest : charity

  DonationManager o-- User
  DonationManager o-- FoodDonation
  DonationManager o-- FoodRequest
  DonationManager --> Clock
  ReportGenerator --> DonationManager
```

## Services and storage

```mermaid
classDiagram
  direction TB

  class Service {
    #_account(manager, user_id)$
    #_require(user, permission)$
  }
  Service <|-- AuthService
  Service <|-- DonorService
  Service <|-- CharityService
  Service <|-- AdminService
  Service <|-- InsightService

  class UnitOfWork {
    +read()
    +write()
  }
  Service --> UnitOfWork
  AuthService --> PasswordHasher
  AuthService --> TokenService
  AuthService --> LoginThrottle

  class StorageBackend {
    <<abstract>>
    +read()*
    +session()*
    +describe()*
  }
  class StorageSession {
    <<abstract>>
    +load()*
    +save(snapshot)*
  }
  StorageBackend <|-- JsonFileStorage
  StorageBackend <|-- PostgresStorage
  StorageBackend <|-- MemoryStorage
  StorageSession <|-- _JsonSession
  StorageSession <|-- _PostgresSession
  StorageSession <|-- _MemorySession

  UnitOfWork --> StorageBackend
  UnitOfWork --> SnapshotMapper
  UnitOfWork ..> DonationManager : builds

  ServiceContainer *-- Service
  ServiceContainer *-- UnitOfWork
```

## Exceptions

```mermaid
classDiagram
  direction LR
  Exception <|-- FoodBridgeError
  FoodBridgeError <|-- ValidationError
  FoodBridgeError <|-- AuthenticationError
  FoodBridgeError <|-- PermissionDeniedError
  FoodBridgeError <|-- NotFoundError
  FoodBridgeError <|-- ConflictError
  FoodBridgeError <|-- TooManyAttemptsError
  FoodBridgeError <|-- StorageError
  FoodBridgeError <|-- ConfigurationError
  ConflictError <|-- DuplicateEmailError
  ConflictError <|-- DuplicateRequestError
  ConflictError <|-- InvalidStatusTransitionError
  ConflictError <|-- InsufficientQuantityError
  ConflictError <|-- DonationExpiredError
  ConflictError <|-- DonationLockedError
```
