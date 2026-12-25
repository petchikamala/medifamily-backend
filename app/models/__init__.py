"""Database tables (like Mongoose models). Import each new model here for Alembic.

The rules on allowed values, such as age and blood group, are in the first migration.
"""

from app.models.device import Device
from app.models.family_invite import FamilyInvite
from app.models.family_link import FamilyLink
from app.models.family_member import FamilyMember
from app.models.profile import Profile
from app.models.sos import SosAlert, SosRecipient
from app.models.upload import Upload

__all__ = [
    "Device",
    "FamilyInvite",
    "FamilyLink",
    "FamilyMember",
    "Profile",
    "SosAlert",
    "SosRecipient",
    "Upload",
]
