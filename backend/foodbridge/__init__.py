"""FoodBridge – Food Donation Management System.

Package layout (each layer only depends on the layers above it in this list):

    foodbridge.domain    Pure object-oriented business model (users, donations, requests,
                         the DonationManager and the ReportGenerator). No web or storage code.
    foodbridge.security  Password hashing and signed session tokens.
    foodbridge.storage   Persistence adapters (JSON file, PostgreSQL, in-memory) behind one
                         abstract interface, plus the mapper between objects and records.
    foodbridge.services  Application services: one transaction per use case.
    foodbridge.seed      Realistic demonstration data, replayed through the real business rules.
    foodbridge.api       FastAPI HTTP layer: routes, schemas, authentication dependencies.
"""

__version__ = "1.0.0"
