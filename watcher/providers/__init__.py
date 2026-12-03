"""Adapter registry. Each module defines fetch(company, http, roles) -> list[Job] and may
define fetch_details(job, http) -> Details.

Darwinbox, Keka and SuccessFactors are designed in the
design doc (section 4) and detected by check-company, but not built until a company needs one.
"""

from . import amazon, ashby, atlassian, greenhouse, jibe, jsonld, lever, oraclecloud, phenom, playwright_adapter, sitemap, smartrecruiters, workday

PROVIDERS: dict = {
    "amazon": amazon,
    "ashby": ashby,
    "atlassian": atlassian,
    "greenhouse": greenhouse,
    "jibe": jibe,
    "jsonld": jsonld,
    "lever": lever,
    "oraclecloud": oraclecloud,
    "phenom": phenom,
    "playwright": playwright_adapter,
    "sitemap": sitemap,
    "smartrecruiters": smartrecruiters,
    "workday": workday,
}
