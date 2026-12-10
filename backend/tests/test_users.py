"""Accounts: registration, authentication, encapsulation and the user class hierarchy."""

from __future__ import annotations

import pytest

from foodbridge.domain import (
    Administrator,
    AuthenticationError,
    Charity,
    DonationManager,
    Donor,
    DuplicateEmailError,
    Permission,
    PermissionDeniedError,
    Role,
    User,
    ValidationError,
)
from foodbridge.domain.enums import DonorType
from foodbridge.security.passwords import PasswordHasher
from tests.conftest import PASSWORD, Factory


class TestRegistration:
    def test_donor_registration_normalises_email_and_hashes_password(self, make: Factory) -> None:
        donor = make.donor(email="  Chef@Example.COM ", donor_type="hotel")
        assert isinstance(donor, Donor)
        assert donor.email == "chef@example.com"
        assert donor.donor_type is DonorType.HOTEL
        record = donor.to_record()
        assert record["password_hash"].startswith("pbkdf2_sha256$")
        assert PASSWORD not in str(record)

    def test_charity_requires_a_registration_number(self, make: Factory) -> None:
        with pytest.raises(ValidationError) as error:
            make.charity(registration_number="")
        assert error.value.field == "registration_number"

    def test_charity_registration_number_is_uppercased(self, make: Factory) -> None:
        assert make.charity(registration_number="pk-lhr-77").registration_number == "PK-LHR-77"

    def test_administrators_cannot_self_register(
        self, manager: DonationManager, hasher: PasswordHasher
    ) -> None:
        with pytest.raises(PermissionDeniedError):
            manager.register_user(
                Role.ADMINISTRATOR,
                name="Mallory",
                email="mallory@example.com",
                password=PASSWORD,
                hasher=hasher,
                phone="+92 300 1234567",
                city="Lahore",
            )
        assert not manager.has_administrator()

    def test_duplicate_email_is_rejected_case_insensitively(self, make: Factory) -> None:
        make.donor(email="same@example.com")
        with pytest.raises(DuplicateEmailError):
            make.charity(email="SAME@example.com")

    @pytest.mark.parametrize(
        ("password", "message"),
        [
            ("", "required"),
            ("short1", "at least 8"),
            ("lettersonly", "letter and one number"),
            ("1234567890", "letter and one number"),
            ("a1" * 70, "at most 128"),
        ],
    )
    def test_weak_passwords_are_rejected(self, make: Factory, password: str, message: str) -> None:
        with pytest.raises(ValidationError, match=message):
            make.donor(password=password)

    @pytest.mark.parametrize("email", ["", "not-an-email", "a@b", "two@@example.com"])
    def test_invalid_emails_are_rejected(self, make: Factory, email: str) -> None:
        with pytest.raises(ValidationError) as error:
            make.donor(email=email)
        assert error.value.field == "email"

    def test_donors_need_phone_and_city(self, make: Factory) -> None:
        with pytest.raises(ValidationError):
            make.donor(phone="")
        with pytest.raises(ValidationError):
            make.donor(city="")

    def test_invalid_phone_number_is_rejected(self, make: Factory) -> None:
        with pytest.raises(ValidationError) as error:
            make.donor(phone="call me maybe")
        assert error.value.field == "phone"

    def test_unknown_donor_type_is_a_validation_error(self, make: Factory) -> None:
        with pytest.raises(ValidationError, match="donor type"):
            make.donor(donor_type="spaceship")

    def test_stray_profile_fields_are_ignored(self, make: Factory) -> None:
        donor = make.donor(registration_number="IGNORED-1")
        assert not hasattr(donor, "registration_number")


class TestAuthentication:
    def test_correct_credentials_return_the_user(
        self, make: Factory, manager: DonationManager, hasher: PasswordHasher
    ) -> None:
        donor = make.donor(email="login@example.com")
        assert manager.authenticate(" LOGIN@example.com", PASSWORD, hasher) is donor

    @pytest.mark.parametrize(
        ("email", "password"),
        [("login@example.com", "Wrong1234"), ("nobody@example.com", PASSWORD)],
    )
    def test_wrong_credentials_give_one_generic_message(
        self,
        make: Factory,
        manager: DonationManager,
        hasher: PasswordHasher,
        email: str,
        password: str,
    ) -> None:
        make.donor(email="login@example.com")
        with pytest.raises(AuthenticationError, match="Incorrect email or password"):
            manager.authenticate(email, password, hasher)

    def test_change_password_requires_the_current_one(
        self, make: Factory, hasher: PasswordHasher
    ) -> None:
        donor = make.donor()
        with pytest.raises(ValidationError) as error:
            donor.change_password("Wrong1234", "NewSecret1", hasher)
        assert error.value.field == "current_password"

    def test_change_password_invalidates_older_sessions(
        self, make: Factory, hasher: PasswordHasher
    ) -> None:
        donor = make.donor()
        version = donor.session_version
        donor.change_password(PASSWORD, "NewSecret1", hasher)
        assert donor.session_version == version + 1
        assert donor.verify_password("NewSecret1", hasher)
        assert not donor.verify_password(PASSWORD, hasher)

    def test_new_password_must_meet_the_policy(self, make: Factory, hasher: PasswordHasher) -> None:
        with pytest.raises(ValidationError) as error:
            make.donor().change_password(PASSWORD, "weak", hasher)
        assert error.value.field == "new_password"


class TestEncapsulation:
    def test_password_hash_is_private_and_name_mangled(self, make: Factory) -> None:
        donor = make.donor()
        assert "_User__password_hash" in vars(donor)
        assert not hasattr(donor, "__password_hash")
        assert not hasattr(donor, "password_hash")

    def test_name_setter_validates(self, make: Factory) -> None:
        donor = make.donor()
        with pytest.raises(ValidationError):
            donor.name = "x"
        donor.name = "  Green   Bowl  "
        assert donor.name == "Green Bowl"

    def test_email_is_read_only(self, make: Factory) -> None:
        donor = make.donor()
        with pytest.raises(AttributeError):
            donor.email = "new@example.com"  # type: ignore[misc]

    def test_profile_update_is_all_or_nothing(self, make: Factory) -> None:
        donor = make.donor(name="Original Name", city="Lahore")
        with pytest.raises(ValidationError):
            donor.update_profile(name="New Name", phone="not a phone")
        assert donor.name == "Original Name"
        changed = donor.update_profile(name="New Name", city="Karachi")
        assert set(changed) == {"name", "city"}
        assert (donor.name, donor.contact.city) == ("New Name", "Karachi")


class TestHierarchy:
    def test_each_role_maps_to_its_class(self) -> None:
        assert User.class_for_role(Role.DONOR) is Donor
        assert User.class_for_role("charity") is Charity
        assert User.class_for_role("administrator") is Administrator

    def test_unknown_role_is_rejected(self) -> None:
        with pytest.raises(ValidationError):
            User.class_for_role("superuser")

    def test_permissions_differ_by_role(self, make: Factory) -> None:
        donor, charity, admin = make.donor(), make.charity(), make.admin()
        assert donor.can(Permission.CREATE_DONATION)
        assert not donor.can(Permission.SUBMIT_REQUEST)
        assert charity.can(Permission.SUBMIT_REQUEST)
        assert not charity.can(Permission.REVIEW_REQUESTS)
        assert admin.can(Permission.REVIEW_REQUESTS)
        assert not admin.can(Permission.CREATE_DONATION)

    def test_require_raises_a_helpful_error(self, make: Factory) -> None:
        with pytest.raises(PermissionDeniedError, match="Donor accounts cannot approve"):
            make.donor().require(Permission.REVIEW_REQUESTS, "approve requests")

    def test_records_round_trip_through_the_right_subclass(self, make: Factory) -> None:
        for user in (make.donor(), make.charity(), make.admin()):
            copy = User.from_record(user.to_record())
            assert type(copy) is type(user)
            assert copy == user  # same identity (class + id)...
            assert copy is not user  # ...but a different object
            assert copy.to_record() == user.to_record()

    def test_equal_objects_share_a_hash(self, make: Factory) -> None:
        donor = make.donor()
        assert len({donor, User.from_record(donor.to_record())}) == 1

    def test_users_of_different_classes_are_never_equal(self, make: Factory) -> None:
        donor = make.donor()
        record = donor.to_record() | {"role": "charity", "registration_number": "PK-1234"}
        assert User.from_record(record) != donor

    def test_ids_use_the_class_prefix(self, make: Factory) -> None:
        assert make.donor().id.startswith("DNR-")
        assert make.charity().id.startswith("CHR-")
        assert make.admin().id.startswith("ADM-")

    def test_administrators_do_not_need_contact_details(self, make: Factory) -> None:
        admin = make.admin()
        assert admin.contact.phone == ""

    def test_users_listing_filters_by_role_and_query(
        self, make: Factory, manager: DonationManager
    ) -> None:
        make.donor(name="Alpha Foods")
        make.donor(name="Beta Bakery")
        make.charity(name="Gamma Shelter")
        assert {u.name for u in manager.users(Role.DONOR)} == {"Alpha Foods", "Beta Bakery"}
        assert [u.name for u in manager.users(query="bakery")] == ["Beta Bakery"]
        assert len(manager.users(Role.DONOR, Role.CHARITY)) == 3
