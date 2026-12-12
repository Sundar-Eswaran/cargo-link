# Shelf-Life / Expiry-Aware Compatibility — Basic Logic

shelf_margin_days = remaining_shelf_life_days - estimated_transit_days

- shelf_margin_days >= 10  -> generally acceptable
- 0 <= shelf_margin_days < 10 -> CONDITIONAL, flagged for review
- shelf_margin_days < 0 -> cargo would expire before/at delivery -> REJECTED

This is a simplified prototype rule, not a food-safety or pharma-compliance standard.
