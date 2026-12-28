#!/usr/bin/env python3
"""Unique-match rule: an edit may be applied automatically only if its `before` text occurs exactly once.

Zero matches means the case changed after the proposal was made. Several matches mean the edit is ambiguous.
In both situations a person edits the case by hand.
"""
from __future__ import annotations


def can_apply(case_text: str, before: str) -> tuple[bool, str]:
    if not before.strip():
        return False, "empty 'before' text"
    n = case_text.count(before)
    if n == 1:
        return True, "exactly one match"
    return False, "no match: the case changed since the proposal" if n == 0 else f"{n} matches: ambiguous edit"


def apply(case_text: str, before: str, after: str) -> str:
    ok, why = can_apply(case_text, before)
    if not ok:
        raise ValueError(why)
    return case_text.replace(before, after, 1)
