def v(e, name):
    return getattr(e, name).value if hasattr(e, name) else None

def entry_to_dict(entry):
    if not entry:
        return None
    return {
        "dn": v(entry, "distinguishedName") or entry.entry_dn,
        "email": v(entry, "mail") or v(entry, "userPrincipalName"),
        "username": v(entry, "sAMAccountName"),
        "first_name": v(entry, "givenName"),
        "last_name": v(entry, "sn"),
        "display_name": v(entry, "displayName"),
        "phone_number": v(entry, "telephoneNumber") or v(entry, "mobile"),
        "title": v(entry, "title"),
        "department": v(entry, "department"),
        "photo": v(entry, "thumbnailPhoto"),
    }
