# Sample data

Invented but consistent data for six domains, for trying out AiREC. The Domains page trains on it with "Train on sample data", and you can upload the files in Recommender Studio.

| Domain | Recommends (`target_column`) |
|---|---|
| `logistics_carriers` | `carrier_name` |
| `logistics_lanes` | `lane_id` |
| `logistics_warehouses` | `warehouse_id` |
| `supply_chain_suppliers` | `supplier_name` |
| `supply_chain_materials` | `material_id` |
| `supply_chain_skus` | `sku_id` |

Each domain has two files:

- `*_content.csv`: one row per item, with its `item_id`, its name and what is known about it. Cells such as `Delhi|Mumbai` hold several values.
- `*_interactions.csv`: ratings from 1 to 5, with `user_id`, `item_id` and `rating`, and some figures about the work behind them.

| Model type | Files |
|---|---|
| Content | Items |
| Parameter-driven | Items, with a target column |
| Collaborative | Ratings |
| Hybrid | Both |

Places, distances, times and prices agree with each other, and ratings follow each item's quality and each user's taste, so a trained model has something to learn. `python generate_agent_datasets.py` builds the same files again (needs numpy and pandas).
