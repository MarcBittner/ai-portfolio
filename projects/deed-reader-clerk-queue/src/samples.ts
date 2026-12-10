import { Parcel } from "./types";

export const ROLL: Parcel[] = [
  { parcelId: "14-032-007", owner: "Maria L. Ortega", address: "118 Cedar Hollow Rd" },
  { parcelId: "14-032-019", owner: "Samuel T. Boyd", address: "142 Cedar Hollow Rd" },
  { parcelId: "09-117-004", owner: "Linda M. Carver", address: "27 Mill Pond Ct" },
  { parcelId: "22-004-031", owner: "James R. Okafor", address: "905 Prairie View Dr" },
  { parcelId: "17-208-012", owner: "Ellen P. Strand", address: "64 Juniper Ln" },
];

export type Sample = { id: string; title: string; hint: string; text: string };

export const SAMPLES: Sample[] = [
  {
    id: "clean",
    title: "1. A clean warranty deed",
    hint: "Everything matches the tax roll. One click to approve.",
    text: `WARRANTY DEED
Example County Recorder, Instrument 2026-004417

This deed is dated March 3, 2026, between MARIA L. ORTEGA, Grantor, and DANIEL K. WU and PRIYA S. WU, Grantee.
For the sum of $412,500 paid, the Grantor conveys and warrants to the Grantee the following property:
Lot 7, Block 3, Cedar Hollow Subdivision. Parcel ID: 14-032-007.`,
  },
  {
    id: "smudged",
    title: "2. A smudged scan",
    hint: "The scanner read letters where the parcel number has digits.",
    text: `WARRANTY DEED
Example County Recorder, lnstrument 2026-004502

This deed is dated March 9, 2026, between SAMUEL T. BOYD, Grantor, and HANNAH R. KIM, Grantee.
For the sum of $388,000 paid, the Grantor conveys and warrants to the Grantee the following property:
Lot 19, Block 3, Cedar Ho11ow Subdivision. Parcel ID: 14-O32-Ol9.`,
  },
  {
    id: "seller",
    title: "3. The seller is not the owner on record",
    hint: "A missing earlier deed, or the wrong parcel.",
    text: `GRANT DEED
Example County Recorder, Instrument 2026-004611

This deed is dated March 12, 2026, between VICTOR A. MENDEZ, Grantor, and OLIVIA J. PARK, Grantee.
For the sum of $265,000 paid, the Grantor grants to the Grantee the following property:
Unit 4, Mill Pond Court Townhomes. Parcel ID: 09-117-004.`,
  },
  {
    id: "partial",
    title: "4. Only half the property changes hands",
    hint: "The tax roll must not drop the other owner.",
    text: `QUITCLAIM DEED
Example County Recorder, Instrument 2026-004650

This deed is dated March 15, 2026, between JAMES R. OKAFOR, Grantor, and ADA N. OKAFOR, Grantee.
For the sum of $10 and family affection, the Grantor quitclaims to the Grantee an undivided one-half interest in:
Lot 31, Prairie View Addition. Parcel ID: 22-004-031.`,
  },
  {
    id: "trust",
    title: "5. A trustee sells, with no price stated",
    hint: "A person has to check the authority to sell and code the sale.",
    text: `TRUSTEE'S DEED
Example County Recorder, Instrument 2026-004702

This deed is dated March 18, 2026, between ELLEN P. STRAND, as Trustee of the Strand Family Trust, Grantor, and MARCUS L. REED, Grantee.
For good and valuable consideration, the Grantor conveys to the Grantee the following property:
Lot 12, Juniper Lane Estates. Parcel ID: 17-208-012.`,
  },
];
