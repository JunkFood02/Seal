"""10 market-trending themes + native GTK system theme for Seal Linux."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """Color tokens for a Seal Linux GTK 4 theme."""

    key: str
    name: str
    is_dark: bool
    bg: str
    header_bg: str
    surface: str
    surface_alt: str
    border: str
    fg: str
    fg_muted: str
    accent: str
    accent_fg: str
    danger: str
    success: str
    warn: str


THEMES: dict[str, ThemePalette] = {
    "system": ThemePalette(
        key="system",
        name="System Native (Mint-Y / GTK)",
        is_dark=False,
        bg="@window_bg_color",
        header_bg="@headerbar_bg_color",
        surface="alpha(@window_fg_color, 0.04)",
        surface_alt="alpha(@window_fg_color, 0.08)",
        border="alpha(@window_fg_color, 0.12)",
        fg="@window_fg_color",
        fg_muted="alpha(@window_fg_color, 0.72)",
        accent="#1c71d8",
        accent_fg="#ffffff",
        danger="#c01c28",
        success="#26a269",
        warn="#e66100",
    ),
    "catppuccin-mocha": ThemePalette(
        key="catppuccin-mocha",
        name="Catppuccin Mocha",
        is_dark=True,
        bg="#1e1e2e",
        header_bg="#181825",
        surface="#252536",
        surface_alt="#313244",
        border="#45475a",
        fg="#cdd6f4",
        fg_muted="#a6adc8",
        accent="#cba6f7",
        accent_fg="#11111b",
        danger="#f38ba8",
        success="#a6e3a1",
        warn="#fab387",
    ),
    "catppuccin-latte": ThemePalette(
        key="catppuccin-latte",
        name="Catppuccin Latte",
        is_dark=False,
        bg="#eff1f5",
        header_bg="#e6e9ef",
        surface="#ffffff",
        surface_alt="#dce0e8",
        border="#bcc0cc",
        fg="#4c4f69",
        fg_muted="#6c6f85",
        accent="#8839ef",
        accent_fg="#ffffff",
        danger="#d20f39",
        success="#40a02b",
        warn="#fe640b",
    ),
    "tokyo-night": ThemePalette(
        key="tokyo-night",
        name="Tokyo Night",
        is_dark=True,
        bg="#1a1b26",
        header_bg="#16161e",
        surface="#24283b",
        surface_alt="#2f3549",
        border="#3b4261",
        fg="#c0caf5",
        fg_muted="#9aa5ce",
        accent="#7aa2f7",
        accent_fg="#15161e",
        danger="#f7768e",
        success="#9ece6a",
        warn="#e0af68",
    ),
    "dracula": ThemePalette(
        key="dracula",
        name="Dracula",
        is_dark=True,
        bg="#282a36",
        header_bg="#21222c",
        surface="#303341",
        surface_alt="#44475a",
        border="#565a73",
        fg="#f8f8f2",
        fg_muted="#bdbfd0",
        accent="#bd93f9",
        accent_fg="#1e1f29",
        danger="#ff5555",
        success="#50fa7b",
        warn="#ffb86c",
    ),
    "nord": ThemePalette(
        key="nord",
        name="Nord",
        is_dark=True,
        bg="#2e3440",
        header_bg="#272c36",
        surface="#3b4252",
        surface_alt="#434c5e",
        border="#4c566a",
        fg="#eceff4",
        fg_muted="#d8dee9",
        accent="#88c0d0",
        accent_fg="#1f242d",
        danger="#bf616a",
        success="#a3be8c",
        warn="#ebcb8b",
    ),
    "gruvbox-dark": ThemePalette(
        key="gruvbox-dark",
        name="Gruvbox Dark",
        is_dark=True,
        bg="#282828",
        header_bg="#1d2021",
        surface="#32302f",
        surface_alt="#3c3836",
        border="#504945",
        fg="#ebdbb2",
        fg_muted="#bdae93",
        accent="#fabd2f",
        accent_fg="#1d2021",
        danger="#fb4934",
        success="#b8bb26",
        warn="#fe8019",
    ),
    "rose-pine": ThemePalette(
        key="rose-pine",
        name="Rosé Pine",
        is_dark=True,
        bg="#191724",
        header_bg="#13111c",
        surface="#1f1d2e",
        surface_alt="#26233a",
        border="#403d52",
        fg="#e0def4",
        fg_muted="#908caa",
        accent="#ebbcba",
        accent_fg="#191724",
        danger="#eb6f92",
        success="#9ccfd8",
        warn="#f6c177",
    ),
    "one-dark": ThemePalette(
        key="one-dark",
        name="One Dark Pro",
        is_dark=True,
        bg="#21252b",
        header_bg="#1b1e23",
        surface="#282c34",
        surface_alt="#323842",
        border="#3e4451",
        fg="#abb2bf",
        fg_muted="#828997",
        accent="#61afef",
        accent_fg="#1b1e23",
        danger="#e06c75",
        success="#98c379",
        warn="#e5c07b",
    ),
    "solarized-light": ThemePalette(
        key="solarized-light",
        name="Solarized Light",
        is_dark=False,
        bg="#fdf6e3",
        header_bg="#eee8d5",
        surface="#fffdf5",
        surface_alt="#eee8d5",
        border="#d5ceb8",
        fg="#586e75",
        fg_muted="#657b83",
        accent="#268bd2",
        accent_fg="#ffffff",
        danger="#dc322f",
        success="#859900",
        warn="#cb4b16",
    ),
    "material-ocean": ThemePalette(
        key="material-ocean",
        name="Material Ocean",
        is_dark=True,
        bg="#0f111a",
        header_bg="#090b10",
        surface="#161925",
        surface_alt="#1f2435",
        border="#2b3147",
        fg="#d6deeb",
        fg_muted="#8f9bb3",
        accent="#38bdf8",
        accent_fg="#090b10",
        danger="#f07178",
        success="#2dd4bf",
        warn="#ffcb6b",
    ),
}

THEME_CHOICES: list[tuple[str, str]] = [(k, t.name) for k, t in THEMES.items()]


def get_theme(key: str) -> ThemePalette:
    """Return ThemePalette for key, falling back to material-ocean or system."""
    return THEMES.get(key, THEMES["system"])


def generate_theme_css(theme_key: str) -> str:
    """Build complete GTK 4 CSS stylesheet for the selected theme."""
    t = get_theme(theme_key)

    base_css = f"""
.seal-card {{
    background-color: {t.surface};
    border: 1px solid {t.border};
    border-radius: 14px;
    padding: 14px;
}}
.seal-preview-card {{
    background-color: {t.surface_alt};
    border: 1px solid {t.border};
    border-radius: 12px;
    padding: 12px;
}}
.seal-title {{
    font-size: 16pt;
    font-weight: 700;
}}
.seal-subtitle {{
    font-size: 9.5pt;
    color: {t.fg_muted};
}}
.seal-section-title {{
    font-size: 10.5pt;
    font-weight: 700;
    margin-bottom: 4px;
}}
.seal-pill {{
    background-color: alpha({t.accent}, 0.16);
    color: {t.accent};
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}
.seal-pill-warn {{
    background-color: alpha({t.warn}, 0.20);
    color: {t.warn};
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}
.seal-toast {{
    background-color: {t.surface_alt};
    border: 1px solid {t.accent};
    border-radius: 10px;
    padding: 8px 12px;
}}
.seal-toast-error {{
    background-color: alpha({t.danger}, 0.16);
    border: 1px solid {t.danger};
    border-radius: 10px;
    padding: 8px 12px;
}}
.seal-log-view {{
    font-family: monospace;
    font-size: 9pt;
}}
.seal-progress-meta {{
    font-size: 9pt;
    color: {t.fg_muted};
}}
"""
    if theme_key == "system":
        return base_css

    return (
        base_css
        + f"""
window.seal-themed {{
    background-color: {t.bg};
    color: {t.fg};
}}
window.seal-themed headerbar {{
    background-color: {t.header_bg};
    color: {t.fg};
    border-bottom: 1px solid {t.border};
}}
window.seal-themed label {{
    color: {t.fg};
}}
window.seal-themed entry {{
    background-color: {t.surface_alt};
    color: {t.fg};
    border: 1px solid {t.border};
    border-radius: 8px;
    caret-color: {t.accent};
}}
window.seal-themed entry:focus-within {{
    border-color: {t.accent};
}}
window.seal-themed button {{
    background-image: none;
    background-color: {t.surface_alt};
    color: {t.fg};
    border: 1px solid {t.border};
    border-radius: 8px;
}}
window.seal-themed button:hover {{
    background-color: alpha({t.accent}, 0.18);
    border-color: {t.accent};
}}
window.seal-themed button.suggested-action {{
    background-color: {t.accent};
    color: {t.accent_fg};
    border-color: {t.accent};
    font-weight: 600;
}}
window.seal-themed button.suggested-action label {{
    color: {t.accent_fg};
}}
window.seal-themed button.suggested-action:hover {{
    opacity: 0.9;
}}
window.seal-themed button.destructive-action {{
    background-color: {t.danger};
    color: #ffffff;
    border-color: {t.danger};
    font-weight: 600;
}}
window.seal-themed button.destructive-action label {{
    color: #ffffff;
}}
window.seal-themed progressbar trough {{
    background-color: {t.surface_alt};
    border-radius: 999px;
    min-height: 12px;
}}
window.seal-themed progressbar progress {{
    background-color: {t.accent};
    border-radius: 999px;
    min-height: 12px;
}}
window.seal-themed list,
window.seal-themed listview,
window.seal-themed textview,
window.seal-themed textview text {{
    background-color: {t.surface};
    color: {t.fg};
}}
window.seal-themed checkbutton check {{
    background-color: {t.surface_alt};
    border: 1px solid {t.border};
}}
window.seal-themed checkbutton:checked check {{
    background-color: {t.accent};
    color: {t.accent_fg};
    border-color: {t.accent};
}}
window.seal-themed popover contents {{
    background-color: {t.surface};
    color: {t.fg};
    border: 1px solid {t.border};
}}
"""
    )
