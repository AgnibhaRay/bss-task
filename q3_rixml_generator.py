"""
Generate a RIXML XML file from a dictionary of report metadata.

We use ElementTree to build the XML tree programmatically instead of
string templates. That way we never have to worry about escaping special
characters in titles or abstracts — the library handles all of that for us.

RIXML is the standard format brokerages and research providers use to
exchange research report metadata. The structure looks roughly like:

  Research
    └─ Product
         ├─ Content   (title, abstract)
         └─ Context   (company, analyst, rating)
"""

import xml.etree.ElementTree as ET
from datetime import datetime


def generate_rixml(metadata: dict) -> str:
    """
    Build a RIXML XML string from a report metadata dict.

    Expects these keys: title, abstract, analyst_name, analyst_email,
    company_name, bloomberg_ticker, rating (Buy/Hold/Sell), published_at.

    Returns a pretty-printed XML string with declaration.
    """

    RIXML_NS = "http://www.rixml.org/2005/1/RIXML"

    # root element — carries the namespace and schema version
    research = ET.Element("Research", attrib={
        "xmlns": RIXML_NS,
        "researchVersion": "2.0",
        "createDateTime": metadata["published_at"],
        "language": "eng",
    })

    product = ET.SubElement(research, "Product", attrib={
        "productID": _make_product_id(metadata),
        "publicationDateTime": metadata["published_at"],
    })

    # -- what the report says (title + abstract) --
    content = ET.SubElement(product, "Content")

    title_el = ET.SubElement(content, "Title")
    title_el.text = metadata["title"]

    abstract_el = ET.SubElement(content, "Abstract")
    abstract_el.text = metadata["abstract"]

    # -- who/what the report is about --
    context = ET.SubElement(product, "Context")

    # the company being covered
    issuer_el = ET.SubElement(context, "IssuerDetails")
    issuer = ET.SubElement(issuer_el, "Issuer", attrib={
        "issuerName": metadata["company_name"],
    })
    ET.SubElement(issuer, "SecurityID", attrib={
        "idType": "Bloomberg",
        "idValue": metadata["bloomberg_ticker"],
    })

    # the analyst who wrote it
    analyst_el = ET.SubElement(context, "ProductTeam")
    analyst = ET.SubElement(analyst_el, "Analyst")

    # RIXML wants first/last name split out separately
    analyst_name_parts = metadata["analyst_name"].split(maxsplit=1)
    first_name = analyst_name_parts[0]
    last_name = analyst_name_parts[1] if len(analyst_name_parts) > 1 else ""

    person_name = ET.SubElement(analyst, "PersonName")
    ET.SubElement(person_name, "GivenName").text = first_name
    ET.SubElement(person_name, "FamilyName").text = last_name

    email_el = ET.SubElement(analyst, "ContactInfo")
    ET.SubElement(email_el, "Email").text = metadata["analyst_email"]

    # the actual Buy/Hold/Sell call
    ET.SubElement(context, "Recommendation", attrib={
        "ratingType": "investmentRating",
        "currentRating": metadata["rating"],
    })

    # turn the tree into a nicely formatted string
    ET.indent(research, space="  ")
    return ET.tostring(research, encoding="unicode", xml_declaration=True)


def _make_product_id(metadata: dict) -> str:
    """Quick deterministic ID from ticker + date, e.g. RPT-AAPL-US-Equity-2025-07-20."""
    ticker_slug = metadata["bloomberg_ticker"].replace(" ", "-")
    date_slug = metadata["published_at"][:10]
    return f"RPT-{ticker_slug}-{date_slug}"


if __name__ == "__main__":
    sample_metadata = {
        "title": "Apple Inc. — Initiating Coverage with Buy Rating",
        "abstract": (
            "We initiate coverage of Apple Inc. with a Buy rating and a 12-month "
            "price target of $210. Strong services growth and the upcoming product "
            "cycle underpin our positive outlook."
        ),
        "analyst_name": "Jane Doe",
        "analyst_email": "jane.doe@example.com",
        "company_name": "Apple Inc.",
        "bloomberg_ticker": "AAPL US Equity",
        "rating": "Buy",
        "published_at": "2025-07-20T08:00:00Z",
    }

    print(generate_rixml(sample_metadata))
