from __future__ import annotations

BACKGROUND = "#101014"
CYAN = "#00f0ff"
PURPLE = "#b57bff"
SURFACE = "#1a1a24"
TEXT = "#e6e6f0"
MUTED = "#7a7a90"
ERROR = "#ff4f8b"
OK = "#3dffa8"

APP_CSS = f"""
Screen {{
    background: {BACKGROUND};
    color: {TEXT};
}}

Header,
Footer {{
    background: {SURFACE};
    color: {CYAN};
}}

#timers {{
    width: 3fr;
    border: round {CYAN};
}}

#timers > .datatable--header {{
    background: {PURPLE};
    text-style: bold;
}}

#timers > .datatable--cursor {{
    background: {PURPLE} 40%;
    color: {CYAN};
}}

#right {{
    width: 2fr;
}}

#detail {{
    border: round {PURPLE};
    padding: 0 1;
    height: auto;
    max-height: 14;
}}

#journal {{
    border: round {CYAN};
}}

#filter {{
    border: tall {PURPLE};
}}

.hidden {{
    display: none;
}}
"""
