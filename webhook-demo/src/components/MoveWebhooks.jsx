"use client";

import { useState } from "react";
import { PackageCheck } from "lucide-react";
import { webhookAddress } from "@/lib/useConnection";
import { Button, Problem } from "./ui";

/** Says that webhooks do not come here, and why. One click changes that. */
export default function MoveWebhooks({ onReceive, children }) {
  const [moving, setMoving] = useState(false);
  const [error, setError] = useState("");
  const move = async () => {
    setMoving(true);
    setError((await onReceive()) || "");
    setMoving(false);
  };
  return (
    <div className="space-y-3">
      <Problem>{children}</Problem>
      {error && (
        <>
          <Problem>{error}</Problem>
          <p className="text-sm text-slate-700 break-words">
            Or enter this address for the app on AiREC&apos;s Webhooks page: <b>{webhookAddress()}</b>
          </p>
        </>
      )}
      <Button Icon={PackageCheck} loading={moving} onClick={move} className="!py-2">
        Send webhooks to this website
      </Button>
    </div>
  );
}
