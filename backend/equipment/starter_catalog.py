"""The categories and tool models a new electrical contractor starts with.

Picked for a commercial electrical shop of roughly $10M a year: the shared, tracked
equipment that moves between jobs, not hand tools each electrician owns. Categories
follow how the field names this equipment. Power tools are split by the work they do,
under one shared prefix, so they sort together. A blank model number means the shop
fills in the one it owns.
"""

STARTER_CATALOG = {
    "Trailers": [
        ("Equipment trailer", "Big Tex", "14ET"),
        ("Dump trailer", "Big Tex", "14LP"),
        ("Utility trailer", "Big Tex", "35SA"),
        ("Cable reel trailer", "", ""),
    ],
    "Tractors": [
        ("Ride-on trencher", "Ditch Witch", "RT45"),
        ("Walk-behind trencher", "Ditch Witch", "C16X"),
        ("Skid steer", "Bobcat", "S650"),
        ("Mini excavator", "Bobcat", "E35"),
    ],
    "Gas powered tools": [
        ("Concrete saw", "Husqvarna", "K 770"),
        ("Walk-behind concrete saw", "Husqvarna", "FS 400 LV"),
        ("Jumping jack", "Wacker Neuson", "BS60-2plus"),
        ("Plate compactor", "Wacker Neuson", "VP1550A"),
    ],
    "Power tools: drilling": [
        ("Cordless hammer drill", "Milwaukee", "2904-20"),
        ("Right-angle drill", "Milwaukee", "2809-20"),
        ("SDS Plus rotary hammer", "Milwaukee", "2912-20"),
        ("SDS Max rotary hammer", "Milwaukee", "2718-20"),
        ("Core drill with stand", "Milwaukee", "MXF301-2CXS"),
        ("Battery concrete nailer", "Hilti", "BX 3-ME-22"),
    ],
    "Power tools: threading": [
        ("Power drive threading machine", "RIDGID", "300"),
        ("Hand-held power drive", "RIDGID", "700"),
        ("Cordless pipe threader", "Milwaukee", "2874-22HD"),
    ],
    "Power tools: cutting": [
        ("Reciprocating saw", "Milwaukee", "2821-20"),
        ("Portable band saw", "Milwaukee", "2929-20"),
        ("Threaded rod cutter", "Milwaukee", "2872-20"),
        ("Angle grinder", "Milwaukee", "2880-20"),
        ("Cordless cable cutter", "Milwaukee", "2672-21"),
    ],
    "Power tools: stapling": [
        ("Cordless cable stapler", "Milwaukee", "2448-20"),
        ("Insulated staple gun", "Arrow", "T59"),
    ],
    "Power tools: knockout": [
        ("Cordless knockout tool", "Milwaukee", "2677-21"),
        ("Ratchet knockout kit", "Greenlee", "7238SB"),
        ("Hydraulic knockout kit", "Greenlee", "7310SB"),
    ],
    "Power tools: crimping": [
        ("Cordless crimper", "Milwaukee", "2679-22"),
    ],
    "Label makers": [
        ("Label printer", "Brady", "M211"),
        ("Label maker", "Brother", "PT-E550W"),
    ],
    "Specialty tools": [
        ("Digital multimeter", "Fluke", "87V MAX"),
        ("Clamp meter", "Fluke", "376 FC"),
        ("Insulation multimeter", "Fluke", "1587 FC"),
        ("Earth ground clamp", "Fluke", "1630-2 FC"),
        ("Phase rotation indicator", "Fluke", "9040"),
        ("Power quality logger", "Fluke", "1738"),
        ("Thermal camera", "Fluke", "TiS20+"),
        ("Wall and concrete scanner", "Bosch", "D-TECT200C"),
        ("Tone and probe kit", "Fluke", "Pro3000"),
        ("Wire tracer", "Fluke", "2052"),
        ("Breaker finder", "Klein Tools", "ET450"),
        ("3-plane line laser", "Milwaukee", "3632-21"),
        ("Rotary laser", "Milwaukee", "3701-21"),
        ("Laser distance meter", "Milwaukee", "48-22-9803"),
    ],
    "Ladders and scaffold": [
        ("6 ft fiberglass stepladder", "Werner", "6206"),
        ("8 ft fiberglass stepladder", "Werner", "6208"),
        ("4 ft podium ladder", "Werner", "PD6204"),
        ("28 ft extension ladder", "Werner", "D6228-2"),
        ("Baker scaffold", "MetalTech", "I-CISC"),
    ],
    "Lifts": [
        ("Scissor lift", "Genie", "GS-1930"),
        ("Vertical mast lift", "Genie", "GR-15"),
    ],
    "Benders": [
        ("3/4 in EMT hand bender", "Klein Tools", "51607"),
        ("1-1/4 in EMT hand bender head", "Greenlee", "843F"),
        ("Mechanical bender", "Greenlee", "1818"),
        ("Electric bender", "Greenlee", "555CX"),
        ("Hydraulic bender", "Greenlee", "881CT"),
    ],
    "Hot boxes and heat blankets": [
        ("PVC hot box", "", ""),
        ("PVC heating blanket", "", ""),
        ("Ground thaw blanket", "", ""),
    ],
    "Rack-A-Tiers": [
        ("Wire dispenser", "Rack-A-Tiers", ""),
        ("Wire wagon", "Rack-A-Tiers", ""),
    ],
    "Spoolers": [
        ("Wire spooler", "", ""),
        ("Reel jack stand", "Greenlee", "683"),
    ],
    "Carts": [
        ("Multi-reel wire cart", "Southwire", "PM06"),
        ("Material cart", "", ""),
    ],
    "Tuggers": [
        ("Small cable puller", "Greenlee", "G3"),
        ("Medium cable puller", "Southwire", "M3K-M"),
        ("Large cable puller", "Greenlee", "6001"),
        ("Power fish tape", "Milwaukee", "2873-20"),
        ("Vacuum fishing system", "Greenlee", "690-15"),
    ],
    "Job boxes": [
        ("Job site box, 48 in", "Knaack", "89"),
        ("Job site box, 60 in", "Knaack", "69"),
    ],
    "Power and lighting": [
        ("Inverter generator", "Honda", "EU2200i"),
        ("Large inverter generator", "Honda", "EU7000iS"),
        ("Battery power station", "Milwaukee", "MXF002-2XC"),
        ("Temporary power box", "Southwire", "19703R02"),
        ("Tower light", "Milwaukee", "2136-20"),
    ],
    "Safety equipment": [
        ("Arc flash suit kit, 40 cal", "Salisbury", "SK40RGL-PP"),
        ("Class 0 rubber glove kit", "Salisbury", "GK011R"),
        ("Fall-arrest harness", "3M DBI-SALA", "1113124"),
        ("Self-retracting lifeline", "3M DBI-SALA", "3101225"),
    ],
}

# The first starter catalog's categories, which the current one replaced.
RETIRED_CATEGORIES = [
    "Cordless power tools",
    "Concrete drilling and fastening",
    "Test and measurement",
    "Conduit bending",
    "Pipe threading",
    "Knockout and crimping",
    "Wire pulling",
    "Fishing and locating",
    "Ladders and lifts",
    "Layout and lasers",
]


def add_starter_catalog(company_id, category_model, tool_model):
    """Add any starter category or model the company doesn't already have, matched by name.

    Takes the model classes so a data migration can pass its historical ones.
    """
    categories = {
        c.name.casefold(): c for c in category_model.objects.filter(company_id=company_id)
    }
    models = {
        name.casefold()
        for name in tool_model.objects.filter(company_id=company_id).values_list("name", flat=True)
    }
    for category_name, entries in STARTER_CATALOG.items():
        category = categories.get(category_name.casefold())
        if category is None:
            category = category_model.objects.create(company_id=company_id, name=category_name)
        tool_model.objects.bulk_create(
            tool_model(
                company_id=company_id,
                category=category,
                name=name,
                manufacturer=manufacturer,
                model_number=number,
            )
            for name, manufacturer, number in entries
            if name.casefold() not in models
        )


def regroup_starter_catalog(company_id, category_model, tool_model):
    """Move models out of the retired starter categories into the current ones, then add the rest.

    Only models still in a retired category move, and only retired categories left empty are
    removed, so a company's own categories and choices stay as they are. No tool changes.
    """
    retired = {name.casefold() for name in RETIRED_CATEGORIES}
    categories = {
        c.name.casefold(): c for c in category_model.objects.filter(company_id=company_id)
    }
    home = {
        name.casefold(): category_name
        for category_name, entries in STARTER_CATALOG.items()
        for name, _, _ in entries
    }
    for model in tool_model.objects.filter(company_id=company_id).select_related("category"):
        target = home.get(model.name.casefold())
        if target is None or model.category.name.casefold() not in retired:
            continue
        category = categories.get(target.casefold())
        if category is None:
            category = category_model.objects.create(company_id=company_id, name=target)
            categories[target.casefold()] = category
        model.category = category
        model.revision += 1
        model.save(update_fields=["category", "revision"])
    for key in retired:
        category = categories.get(key)
        if category and not tool_model.objects.filter(category=category).exists():
            category.delete()
    add_starter_catalog(company_id, category_model, tool_model)
