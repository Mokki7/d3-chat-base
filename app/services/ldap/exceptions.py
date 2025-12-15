class LdapAuthError(Exception):
    """Base for all LDAP auth errors."""
    pass

class LdapConnectError(LdapAuthError):
    """Cannot connect to LDAP server / socket error."""
    pass

class LdapSearchError(LdapAuthError):
    """Search failed (bad base DN/filter or server error)."""
    pass

class LdapBindError(LdapAuthError):
    """Credentials invalid or bind refused."""
    pass

class LdapNotFound(LdapAuthError):
    """User not found in directory."""
    pass
