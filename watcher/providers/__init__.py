"""Adapter registry. Each module defines fetch(company, http, roles) -> list[Job] and may
define fetch_details(job, http) -> Details.

SmartRecruiters, Darwinbox, Keka and SuccessFactors are designed in the
design doc (section 4) and detected by check-company, but not built until a company needs one.
"""

from . import ashby, greenhouse, jibe, jsonld, lever, oraclecloud, phenom, playwright_adapter, sitemap, workday

PROVIDERS: dict = {
    "ashby": ashby,
    "greenhouse": greenhouse,
    "jibe": jibe,
    "jsonld": jsonld,
    "lever": lever,
    "oraclecloud": oraclecloud,
    "phenom": phenom,
    "playwright": playwright_adapter,
    "sitemap": sitemap,
    "workday": workday,
}
