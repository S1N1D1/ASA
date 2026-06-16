"""
auth.py - Optional password protection.

The app remains fully usable WITHOUT a password when no secret is set. Protection
is enabled only if an 'app_password' is configured in Streamlit secrets. No
password is ever hardcoded.
"""
from __future__ import annotations

import streamlit as st


def _configured_password():
    try:
        return st.secrets.get("app_password", None)
    except Exception:
        return None


def check_password() -> bool:
    """Return True if access is allowed. No-op (always True) when no secret set."""
    pw = _configured_password()
    if not pw:
        return True  # no password configured -> open access

    if st.session_state.get("_authed"):
        return True

    st.markdown("### Acacus MNVR Simulator")
    st.caption("This deployment is password protected.")
    entered = st.text_input("Password", type="password")
    if entered:
        if entered == pw:
            st.session_state["_authed"] = True
            return True
        st.error("Incorrect password.")
    return False
