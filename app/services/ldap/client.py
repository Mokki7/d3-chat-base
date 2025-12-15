from ldap3 import Server, Connection, SIMPLE
from app.core.config import settings
from ldap3.core import exceptions as ldap_ex
from .exceptions import LdapConnectError, LdapSearchError, LdapAuthError

ATTRS = [
    "mail", "userPrincipalName", "sAMAccountName",
    "givenName", "sn", "displayName",
    "mobile", "telephoneNumber", "title", "department",
    "thumbnailPhoto", "distinguishedName"
]

def server():
    try:
        return Server(settings.LDAP_SERVER, port=int(settings.LDAP_PORT), get_info=None)
    except Exception as e:
        raise LdapConnectError(str(e))

def admin_conn(srv):
    try:
        return Connection(
            srv,
            user=settings.LDAP_ADMIN_USER,
            password=settings.LDAP_ADMIN_PASSWORD,
            authentication=SIMPLE,
            auto_bind=True,
        )
    except (ldap_ex.LDAPSocketOpenError, ldap_ex.LDAPException) as e:
        raise LdapConnectError(str(e))

def _login_domain(login):
    if "@" in login:
        return login.split("@", 1)[1].lower().strip()
    return None

def _pick_search_bases(login):
    dom = _login_domain(login)
    bases = []

    if dom and settings.LDAP_DOMAIN_KMKL and dom == settings.LDAP_DOMAIN_KMKL and settings.LDAP_BASE_DN_KMKL:
        bases.append(settings.LDAP_BASE_DN_KMKL)
    if dom and settings.LDAP_DOMAIN_KMG and dom == settings.LDAP_DOMAIN_KMG and settings.LDAP_BASE_DN_KMG:
        bases.append(settings.LDAP_BASE_DN_KMG)

    if not dom:
        if settings.LDAP_BASE_DN_KMG:
            bases.append(settings.LDAP_BASE_DN_KMG)
        if settings.LDAP_BASE_DN_KMKL:
            bases.append(settings.LDAP_BASE_DN_KMKL)

    if settings.LDAP_BASE_DN:
        bases.append(settings.LDAP_BASE_DN)

    seen = set()
    result = []
    for b in bases:
        if b and b not in seen:
            seen.add(b)
            result.append(b)
    return result

def search_user(login):
    srv = server()
    try:
        with admin_conn(srv) as c:
            username = login.split("@", 1)[0]
            flt = f"(|(mail={login})(userPrincipalName={login})(sAMAccountName={username}))"

            for base in _pick_search_bases(login):
                ok = c.search(
                    search_base=base,
                    search_filter=flt,
                    attributes=ATTRS,
                    size_limit=1,
                )
                if ok and c.entries:
                    return c.entries[0]
            return None
    except (ldap_ex.LDAPSocketOpenError, ldap_ex.LDAPException) as e:
        raise LdapSearchError(str(e))

def bind_check(user_identifier, password):
    if not password:
        return False
    srv = server()
    try:
        with Connection(srv, user=user_identifier, password=password, authentication=SIMPLE, auto_bind=True):
            return True
    except ldap_ex.LDAPBindError:
        return False
    except ldap_ex.LDAPSocketOpenError as e:
        raise LdapAuthError(str(e))
    except ldap_ex.LDAPException as e:
        raise LdapConnectError(str(e))
