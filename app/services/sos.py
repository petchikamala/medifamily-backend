"""Sending an SOS to everyone in the user's family who has their own login."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.security import CurrentUser
from app.models import Device, FamilyLink, FamilyMember, Profile, SosAlert, SosRecipient
from app.schemas.sos import SosOut, SosPerson
from app.services.profiles import get_or_create_profile
from app.services.push import phone_is_gone, send_push

# The app creates this Android channel, which is loud and can break through Do Not Disturb.
SOS_CHANNEL = "medifamily_sos_emergency"
# If a phone is off, stop trying after a day. A very old SOS would only cause alarm.
KEEP_TRYING_SECONDS = 24 * 60 * 60
HISTORY_SIZE = 50


def clip(value: str, max_bytes: int) -> str:
    """Shortens text. Notifications have a 4 KB limit, and some letters take 3 or 4 bytes."""
    encoded = value.encode()
    if len(encoded) <= max_bytes:
        return value
    return encoded[: max_bytes - 3].decode(errors="ignore") + "…"


def find_recipients(db: Session, user: CurrentUser) -> list[SosRecipient]:
    """Everyone with a login in the user's own family and in the families they joined."""
    my_links = select(FamilyLink).where(FamilyLink.user_id == user.id)
    joined_owner_ids = [link.owner_id for link in db.scalars(my_links)]
    owner_ids = [user.id, *joined_owner_ids]

    member_ids = select(FamilyLink.user_id).where(FamilyLink.owner_id.in_(owner_ids))
    people = select(Profile).where(
        or_(Profile.id.in_(joined_owner_ids), Profile.id.in_(member_ids)), Profile.id != user.id
    )
    # Only the owner of a list says what each person is to them. For anyone else it's "Other".
    relations = {
        owner_id: relation
        for owner_id, relation in db.execute(
            select(FamilyLink.owner_id, FamilyMember.relation)
            .join(FamilyMember, FamilyMember.id == FamilyLink.family_member_id)
            .where(FamilyLink.user_id == user.id)
        )
    }
    return [
        SosRecipient(
            user_id=person.id,
            name=person.full_name or "Someone",
            sender_relation=relations.get(person.id, "Other"),
            phones_alerted=0,
        )
        for person in db.scalars(people)
    ]


def build_message(sender_name: str, note: str, profile: Profile) -> str:
    """The same wording as buildEmergencyMessage in the app."""
    parts = [
        f"MEDIFAMILY SOS ALERT from {sender_name}:",
        note or "Emergency medical assistance needed right away.",
    ]
    if profile.blood_group:
        parts.append(f"Blood Group: {profile.blood_group}")
    diseases = profile.existing_diseases.strip()
    if diseases and diseases != "None":
        parts.append(f"Conditions: {diseases}")
    parts.append("Please call back immediately.")
    return " ".join(parts)


def build_push(alert: SosAlert, recipient: SosRecipient, token: str) -> dict:
    """The app reads `data` in SosContext.tsx, so the names there must match."""
    name = clip(alert.sender_name, 150)
    message = clip(alert.message, 1000)
    return {
        "to": token,
        "title": f"🚨 SOS Alert from {name}",
        "body": message,
        "sound": "default",
        "priority": "high",
        "channelId": SOS_CHANNEL,
        "ttl": KEEP_TRYING_SECONDS,
        "data": {
            "type": "medifamily_sos",
            "direction": "incoming",
            "eventId": str(alert.id),
            "memberName": name,
            "relation": recipient.sender_relation,
            "phone": alert.phone or "",
            "bloodGroup": alert.blood_group or "",
            "existingDiseases": clip(alert.existing_diseases, 300),
            "message": message,
            "timestamp": int(alert.created_at.timestamp() * 1000),
        },
    }


def send_sos(db: Session, user: CurrentUser, note: str) -> SosOut:
    profile = get_or_create_profile(db, user)
    sender_name = profile.full_name or "Someone"
    alert = SosAlert(
        user_id=user.id,
        sender_name=sender_name,
        phone=profile.phone,
        blood_group=profile.blood_group,
        existing_diseases=profile.existing_diseases,
        message=build_message(sender_name, note, profile),
        recipients=find_recipients(db, user),
    )
    db.add(alert)
    db.flush()

    recipients = {recipient.user_id: recipient for recipient in alert.recipients}
    phones = db.execute(
        select(Device.user_id, Device.expo_push_token).where(Device.user_id.in_(recipients))
    ).all()
    messages = [build_push(alert, recipients[owner], token) for owner, token in phones]
    # Save before calling Expo, so the alert is in the history even if that fails.
    db.commit()

    tickets = send_push(messages)
    alerted = dict.fromkeys(recipients, 0)
    gone = []
    for (owner, token), ticket in zip(phones, tickets, strict=True):
        if ticket.get("status") == "ok":
            alerted[owner] += 1
        elif phone_is_gone(ticket):
            gone.append(token)
    save_results(db, alert.id, alerted, gone)
    return sos_out(db.get_one(SosAlert, alert.id), user)


def save_results(
    db: Session, alert_id: int, alerted: dict[uuid.UUID, int], gone: Sequence[str]
) -> None:
    for owner, count in alerted.items():
        db.execute(
            update(SosRecipient)
            .where(SosRecipient.alert_id == alert_id, SosRecipient.user_id == owner)
            .values(phones_alerted=count)
        )
    if gone:
        db.execute(delete(Device).where(Device.expo_push_token.in_(gone)))
    db.commit()


def sos_out(alert: SosAlert, user: CurrentUser) -> SosOut:
    is_mine = alert.user_id == user.id
    people = alert.recipients
    relation = next((p.sender_relation for p in people if p.user_id == user.id), None)
    return SosOut(
        id=alert.id,
        direction="outgoing" if is_mine else "incoming",
        sender_name=alert.sender_name,
        sender_relation=None if is_mine else relation,
        phone=alert.phone,
        blood_group=alert.blood_group,
        existing_diseases=alert.existing_diseases,
        message=alert.message,
        created_at=alert.created_at,
        status="resolved" if alert.resolved_at else "active",
        resolved_at=alert.resolved_at,
        recipients=[SosPerson(name=p.name, phones_alerted=p.phones_alerted) for p in people]
        if is_mine
        else None,
    )


def visible_alerts(user: CurrentUser):
    """Alerts the user sent, and alerts that were sent to them."""
    received = select(SosRecipient.alert_id).where(SosRecipient.user_id == user.id)
    return (
        select(SosAlert)
        .where(or_(SosAlert.user_id == user.id, SosAlert.id.in_(received)))
        .options(selectinload(SosAlert.recipients))
    )


def sos_history(db: Session, user: CurrentUser) -> list[SosOut]:
    newest = visible_alerts(user).order_by(SosAlert.created_at.desc(), SosAlert.id.desc())
    return [sos_out(alert, user) for alert in db.scalars(newest.limit(HISTORY_SIZE))]


def resolve_sos(db: Session, user: CurrentUser, alert_id: int) -> SosOut:
    alert = db.scalar(visible_alerts(user).where(SosAlert.id == alert_id))
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    # Only the first person to resolve it counts.
    db.execute(
        update(SosAlert)
        .where(SosAlert.id == alert_id, SosAlert.resolved_at.is_(None))
        .values(resolved_at=datetime.now(UTC), resolved_by=user.id)
    )
    db.commit()
    return sos_out(alert, user)
