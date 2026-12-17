"""Adapter registry. Each module defines fetch(company, http, roles) -> list[Job] and may
define fetch_details(job, http) -> Details.

Darwinbox, Keka and SuccessFactors are designed in the
design doc (section 4) and detected by check-company, but not built until a company needs one.
"""

from . import amazon, ashby, atlassian, eightfold, greenhouse, jibe, jsonld, lever, mynexthire, oraclecloud, phenom, playwright_adapter, sitemap, smartrecruiters, spire2grow, workday

PROVIDERS: dict = {
    "amazon": amazon,
    "ashby": ashby,
    "atlassian": atlassian,
    "eightfold": eightfold,
    "greenhouse": greenhouse,
    "jibe": jibe,
    "jsonld": jsonld,
    "lever": lever,
    "mynexthire": mynexthire,
    "oraclecloud": oraclecloud,
    "phenom": phenom,
    "playwright": playwright_adapter,
    "sitemap": sitemap,
    "smartrecruiters": smartrecruiters,
    "spire2grow": spire2grow,
    "workday": workday,
}
