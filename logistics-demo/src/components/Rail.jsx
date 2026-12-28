"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
import { Activity, BookOpen, Boxes, LayoutDashboard, Send } from "lucide-react";
import { HOME } from "@/lib/cities";
import { desk } from "@/lib/desk";
import { useValue } from "@/lib/store";
import { Mark } from "./Brand";

const PAGES = [
  { href: "/", label: "Overview", Icon: LayoutDashboard, about: "What is on its way" },
  { href: "/ship", label: "Ship", Icon: Send, about: "Plan and book a shipment" },
  { href: "/stock", label: "Stock", Icon: Boxes, about: "Shelves and suppliers" },
  { href: "/directory", label: "Directory", Icon: BookOpen, about: "Carriers, lanes, warehouses…" },
  { href: "/activity", label: "AiREC", Icon: Activity, about: "Requests and models" },
];

/** Shown while the rail is wide. */
const WIDE =
  "transition-opacity duration-200 md:opacity-0 md:group-hover/rail:opacity-100 md:group-has-focus-visible/rail:opacity-100";

/** The pages: a rail that opens under the pointer, and a bar at the bottom of the screen on phones. */
export default function Rail({ link }) {
  const path = usePathname();
  const waiting = useValue(desk).orders.filter((order) => !order.shipment && order.city !== HOME).length;
  return (
    <aside className="group/rail fixed z-40 bg-white border-slate-200 overflow-clip max-md:inset-x-0 max-md:bottom-0 max-md:border-t md:left-0 md:top-0 md:flex md:flex-col md:h-screen md:w-[72px] md:border-r md:transition-all md:duration-300 md:hover:w-[280px] md:hover:shadow-xl md:has-focus-visible:w-[280px]">
      <p className="max-md:hidden flex items-center gap-3 px-3.5 py-4 border-b border-slate-200 bg-rose-50">
        <Mark />
        <span className={`${WIDE} font-main text-xl font-bold whitespace-nowrap text-slate-900`}>Cargo Desk</span>
      </p>
      <nav
        aria-label="Pages"
        className="flex max-md:justify-around max-md:px-2 max-md:py-1.5 md:flex-1 md:flex-col md:gap-1 md:px-3 md:py-6"
      >
        {PAGES.map(({ href, label, Icon, about }) => {
          const active = path === href;
          return (
            <Link
              key={href}
              href={href}
              aria-label={label}
              aria-current={active ? "page" : undefined}
              className="group flex items-center rounded-2xl p-1 hover:bg-slate-50 max-md:flex-col max-md:gap-0.5 md:gap-3"
            >
              <span
                className={`relative grid place-items-center w-10 h-10 shrink-0 rounded-2xl transition-colors ${
                  active ? "text-white" : "text-slate-600 group-hover:bg-slate-200"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="page"
                    className="absolute inset-0 rounded-2xl bg-gradient-to-br from-rose-600 to-cyan-950"
                  />
                )}
                <Icon className="relative w-5 h-5 transition-transform duration-300 group-hover:scale-115 group-hover:-rotate-6" />
                {href === "/" && waiting > 0 && (
                  <span className="absolute -top-1 -right-1 grid place-items-center min-w-4.5 h-4.5 px-1 rounded-full bg-rose-600 ring-2 ring-white text-[11px] font-bold text-white">
                    {waiting}
                    <span className="sr-only"> orders wait for a carrier</span>
                  </span>
                )}
              </span>
              <span className={`md:min-w-0 whitespace-nowrap ${WIDE}`}>
                <span className={`block text-xs md:text-sm font-bold ${active ? "text-slate-900" : "text-slate-600"}`}>
                  {label}
                </span>
                <span className="max-md:hidden block font-sec text-xs text-slate-500 truncate">{about}</span>
              </span>
            </Link>
          );
        })}
      </nav>
      <Link href="/activity" className="max-md:hidden flex items-center gap-3 px-4 py-4 border-t border-slate-200">
        <span className="grid place-items-center w-10 h-10 shrink-0">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 ring-4 ring-emerald-100" />
        </span>
        <span className={`${WIDE} min-w-0 whitespace-nowrap`}>
          <span className="block text-sm font-bold text-slate-900">Connected to AiREC</span>
          <span className="block font-sec text-xs text-slate-500 truncate">
            {link.name}, key ending in {link.keyEnd}
          </span>
        </span>
      </Link>
    </aside>
  );
}
