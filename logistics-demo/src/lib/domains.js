/**
 * The parts of this platform's catalogue. Each is a CSV file in /data and, on AiREC, a model that recommends its rows.
 * `key` is the column that names a row; `hint` finds models whose name suggests that they hold the same data.
 */
export const DOMAINS = {
  carriers: { file: "logistics_carriers", key: "carrier_name", hint: /carrier/i },
  lanes: { file: "logistics_lanes", key: "lane_id", hint: /lane/i },
  warehouses: { file: "logistics_warehouses", key: "warehouse_id", hint: /warehouse/i },
  suppliers: { file: "supply_chain_suppliers", key: "supplier_name", hint: /supplier/i },
  materials: { file: "supply_chain_materials", key: "material_id", hint: /material/i },
  products: { file: "supply_chain_skus", key: "sku_id", hint: /sku|product/i },
};
