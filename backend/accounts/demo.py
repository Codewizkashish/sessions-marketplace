from .models import User

DEMO_ACCOUNTS = {
    User.Role.USER: ("demo.user@example.com", "Demo Seeker"),
    User.Role.CREATOR: ("demo.creator@example.com", "Demo Guide"),
}


def demo_user(role):
    email, name = DEMO_ACCOUNTS[role]
    user = User.objects.filter(email=email).first() or User.objects.create_user(email, name=name)
    if user.role != role:
        # The demo seeker may have been upgraded by an earlier visitor.
        user.role = role
        user.save(update_fields=["role"])
    return user
