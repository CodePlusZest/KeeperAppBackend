from typing import Literal

from pydantic import BaseModel


ThemePreference = Literal["light", "dark"]


class ThemePreferenceUpdate(BaseModel):
    theme_preference: ThemePreference


class ThemePreferenceRead(BaseModel):
    theme_preference: ThemePreference
