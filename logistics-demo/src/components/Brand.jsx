import { Package } from "lucide-react";

export const Mark = ({ className = "" }) => (
  <span
    className={`grid place-items-center w-11 h-11 shrink-0 rounded-2xl bg-gradient-to-br from-rose-700 via-neutral-950 to-cyan-700 ${className}`}
  >
    <Package className="w-6 h-6 text-white" />
  </span>
);

const Brand = () => (
  <p className="flex items-center gap-3 font-main text-xl font-bold text-neutral-900">
    <Mark /> Cargo Desk
  </p>
);

export default Brand;
