# Hazard Classification Reference (for compatibility engine / RAG)

General IMDG-style hazard class categories (for reference/education in this prototype —
NOT a substitute for certified dangerous-goods regulation compliance):

- Class 1: Explosives
- Class 2: Gases (flammable, non-flammable, toxic)
- Class 3: Flammable liquids
- Class 4: Flammable solids
- Class 5: Oxidizing substances
- Class 6: Toxic and infectious substances
- Class 7: Radioactive material
- Class 8: Corrosives
- Class 9: Miscellaneous dangerous goods

Platform rule (prototype-level, not legal advice): any cargo flagged is_hazardous=True is never
auto-consolidated with other cargo; it requires manual provider approval and, in a real
deployment, certified handling procedures.
