/** The kinds of recommendation AiREC offers, in a customer's words. `id` is AiREC's model type, `pick` how to ask without words. */
export const KINDS = [
  {
    id: "content",
    title: "More like this",
    text: "Someone is looking at an item. Show them similar ones.",
    pick: "Pick an item",
    data: "an items file",
  },
  {
    id: "collaborative",
    title: "Picks for a person",
    text: "Use what a person liked before, and what similar people liked.",
    pick: "Pick a person",
    data: "a ratings file",
  },
  {
    id: "hybrid",
    title: "Similar and well rated",
    text: "Combine what items are like with how people rated them.",
    pick: "Choose values",
    data: "an items file and a ratings file",
  },
  {
    id: "parameter_driven",
    title: "Match my needs",
    text: "Set the values you want and get the closest matches.",
    pick: "Choose values",
    data: "an items file",
  },
];

/** "logistics_carriers_20261225_183504" -> "Logistics carriers". */
export const readable = (name) => {
  const words = name
    .replace(/_\d{8}_\d{6}$/, "")
    .replace(/^([a-z]+)_\1_/, "$1_") // "logistics_logistics_carriers"
    .replaceAll("_", " ")
    .trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
};

export const kindOf = (id) => KINDS.find((kind) => kind.id === id);

export const SHOP_COLORS = { Rose: "#f43f5e", Cyan: "#06b6d4", Amber: "#f59e0b", Black: "#262626", Wine: "#881337" };
