"""
Carbon instrument registry.

Catalogs the carbon-related COT instrument families surfaced by the carbon
visualization app: California Carbon Allowances (CCA), Regional Greenhouse Gas
Initiative (RGGI) allowances, Washington Carbon Allowances (WCA), and various
state Renewable Energy Certificates (RECs) and Alternative Energy Credits
(AECs).

Each family wraps a vintage group from `vintage_groups.py` with extra metadata
(program, jurisdiction, instrument kind, display name) so the app can render
human-friendly labels and group families by program.
"""

from typing import Dict, List, Optional

from vintage_groups import VINTAGE_GROUPS, extract_vintage_year


# Family registry keyed by a stable family_id.
#
# vintage_group_key references an entry in vintage_groups.VINTAGE_GROUPS.
# Some CCA listings in vintage_groups have an overlapping broad umbrella
# ('CALIF CARBON', ICE) that mixes the 'ALLOWANCE Vxxxx' and 'ALL VINTAGE xxxx'
# series. We deliberately do NOT expose that umbrella as its own family because
# selecting "All vintages aggregated" on it would double-count contracts that
# also live in the narrower families.
CARBON_FAMILIES: Dict[str, Dict] = {
    'cca_allowance_ice': {
        'display_name': 'California Carbon Allowance (V-series, ICE)',
        'program': 'WCI / California Cap-and-Trade',
        'jurisdiction': 'California + Quebec',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('CALIF CARBON ALLOWANCE', 'ICE FUTURES ENERGY DIV'),
    },
    'cca_allowance_cme': {
        'display_name': 'California Carbon Allowance (V-series, CME)',
        'program': 'WCI / California Cap-and-Trade',
        'jurisdiction': 'California + Quebec',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('CALIF CARBON ALLOWANCE', 'CHICAGO MERCANTILE EXCHANGE'),
    },
    'cca_all_ice': {
        'display_name': 'California Carbon All (Vintage-series, ICE)',
        'program': 'WCI / California Cap-and-Trade',
        'jurisdiction': 'California + Quebec',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('CALIF CARBON ALL', 'ICE FUTURES ENERGY DIV'),
    },
    'rggi_ice': {
        'display_name': 'RGGI (ICE)',
        'program': 'Regional Greenhouse Gas Initiative',
        'jurisdiction': 'RGGI Northeast states',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('RGGI', 'ICE FUTURES ENERGY DIV'),
    },
    'wca_ice': {
        'display_name': 'Washington Carbon Allowance (ICE)',
        'program': 'WA Cap-and-Invest',
        'jurisdiction': 'Washington',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('WASHINGTON CARBON', 'ICE FUTURES ENERGY DIV'),
    },
    'wca_all_ice': {
        'display_name': 'Washington Carbon All (ICE)',
        'program': 'WA Cap-and-Invest',
        'jurisdiction': 'Washington',
        'instrument_kind': 'Carbon Allowance',
        'vintage_group_key': ('WASHINGTON CARBON ALL', 'ICE FUTURES ENERGY DIV'),
    },
    'nj_recs_c2_ice': {
        'display_name': 'New Jersey RECs Class 2 (ICE)',
        'program': 'NJ Renewable Portfolio Standard',
        'jurisdiction': 'New Jersey',
        'instrument_kind': 'REC',
        'vintage_group_key': ('NEW JERSEY RECs CLASS 2', 'ICE FUTURES ENERGY DIV'),
    },
    'pa_aec_t2_ice': {
        'display_name': 'Pennsylvania AEC Tier 2 (ICE)',
        'program': 'PA Alternative Energy Portfolio Standard',
        'jurisdiction': 'Pennsylvania',
        'instrument_kind': 'AEC',
        'vintage_group_key': ('PENNSYLVANIA AEC TIER 2', 'ICE FUTURES ENERGY DIV'),
    },
    'pjm_recs_c1_ice': {
        'display_name': 'PJM Tri-Q RECs Class 1 (ICE)',
        'program': 'PJM Regional RPS',
        'jurisdiction': 'PJM region',
        'instrument_kind': 'REC',
        'vintage_group_key': ('PJM TRI-Q RECs CLASS 1', 'ICE FUTURES ENERGY DIV'),
    },
    'tx_green_e_ice': {
        'display_name': 'Texas Green-E REC (ICE)',
        'program': 'Texas Green-E RPS',
        'jurisdiction': 'Texas',
        'instrument_kind': 'REC',
        'vintage_group_key': ('TX GREEN-E REC', 'ICE FUTURES ENERGY DIV'),
    },
    'tx_rec_crs_ice': {
        'display_name': 'Texas REC CRS (ICE)',
        'program': 'Texas CRS RPS',
        'jurisdiction': 'Texas',
        'instrument_kind': 'REC',
        'vintage_group_key': ('TX REC CRS', 'ICE FUTURES ENERGY DIV'),
    },
}


# Ordered grouping used by the sidebar selector so families cluster by program kind.
INSTRUMENT_KIND_ORDER = ['Carbon Allowance', 'REC', 'AEC']


def list_families() -> List[Dict]:
    """Return all registered families with metadata, ordered by kind then display name."""
    families = []
    for family_id, meta in CARBON_FAMILIES.items():
        families.append({'family_id': family_id, **meta})
    families.sort(key=lambda f: (
        INSTRUMENT_KIND_ORDER.index(f['instrument_kind'])
        if f['instrument_kind'] in INSTRUMENT_KIND_ORDER else len(INSTRUMENT_KIND_ORDER),
        f['display_name'],
    ))
    return families


def get_family(family_id: str) -> Optional[Dict]:
    """Look up a family by id and attach its vintage_group payload."""
    meta = CARBON_FAMILIES.get(family_id)
    if not meta:
        return None
    group = VINTAGE_GROUPS.get(meta['vintage_group_key'])
    if not group:
        return None
    return {
        'family_id': family_id,
        **meta,
        'base_name': group['base_name'],
        'exchange': group['exchange'],
        'vintage_pattern': group['vintage_pattern'],
        'description': group['description'],
        'commodities': list(group['commodities']),
    }


def get_vintages_for_family(family_id: str) -> List[Dict]:
    """Return [{commodity_name, vintage_year}] for the family's contracts, sorted by vintage."""
    family = get_family(family_id)
    if not family:
        return []
    rows = []
    for commodity in family['commodities']:
        rows.append({
            'commodity_name': commodity,
            'vintage_year': extract_vintage_year(commodity),
        })
    rows.sort(key=lambda r: (r['vintage_year'] or '', r['commodity_name']))
    return rows


if __name__ == '__main__':
    print(f"Registered carbon families: {len(CARBON_FAMILIES)}")
    for fam in list_families():
        full = get_family(fam['family_id'])
        vintages = get_vintages_for_family(fam['family_id'])
        print(f"\n[{fam['family_id']}] {fam['display_name']}")
        print(f"  Program:     {fam['program']}")
        print(f"  Kind:        {fam['instrument_kind']}")
        print(f"  Exchange:    {full['exchange']}")
        print(f"  Vintages ({len(vintages)}):")
        for v in vintages:
            print(f"    - {v['commodity_name']} (vintage {v['vintage_year']})")
