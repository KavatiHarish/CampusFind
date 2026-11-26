
from django.core.mail import send_mail
from django.conf import settings


def send_notification_email(subject, message, recipient):
    """
    Common function to send emails.
    """

    if not recipient:
        return False

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return True

    except Exception as error:
        # Log the error rather than exposing credentials
        print(f"Email sending failed: {error}")
        return False


# FEATURE 1: Registration email

def send_welcome_email(user):
    subject = "Welcome to Campus Find!"

    message = f"""
Hello {user.username},

Welcome to Campus Find!

Your account has been successfully registered.

You can now report lost items and find belongings
reported by other students.

Thank you for joining Campus Find!

Regards,
Campus Find Team
"""

    return send_notification_email(
        subject,
        message,
        user.email
    )


# FEATURE 2: Matching item notification

def send_match_email(user, item):
    subject = "Possible Matching Item Found - Campus Find"

    message = f"""
Hello {user.username},

Good news!

A possible matching item has been reported.

Item: {item.title}
Location: {item.location}
Description: {item.description}

Please log in to Campus Find and check the item.

Regards,
Campus Find Team
"""

    return send_notification_email(
        subject,
        message,
        user.email
    )


# FEATURE 3: Contact notification

def send_contact_email(owner, sender, item, contact_message):
    subject = "Someone is interested in your item - Campus Find"

    message = f"""
Hello {owner.username},

Someone has contacted you regarding your reported item.

Item: {item.title}

Student: {sender.username}
Student Email: {sender.email}

Message:
{contact_message}

Please log in to Campus Find to respond.

Regards,
Campus Find Team
"""

    return send_notification_email(
        subject,
        message,
        owner.email
    )


# FEATURE 4: Item status notification

def send_status_email(user, item, old_status, new_status):
    subject = "Your Item Status Has Changed - Campus Find"

    message = f"""
Hello {user.username},

The status of your reported item has changed.

Item: {item.title}

Previous Status: {old_status}
New Status: {new_status}

Please log in to Campus Find to see the latest update.

Regards,
Campus Find Team
"""

    return send_notification_email(
        subject,
        message,
        user.email
    )
