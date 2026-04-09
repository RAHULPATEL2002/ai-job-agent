"use client";

import { memo } from "react";
import { Mail, User } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";

interface ReferralCardProps {
  name: string;
  email?: string;
  status: string;
  note?: string;
  lastContactAt?: string;
  paymentStatus?: string;
  referralPriceInr?: number;
}

const statusVariantMap: Record<string, "default" | "secondary" | "warning" | "success" | "destructive"> = {
  requested: "secondary",
  replied: "default",
  agreed: "warning",
  referred: "success",
  rejected: "destructive",
};

function ReferralCardComponent({
  name,
  email,
  status,
  note,
  lastContactAt,
  paymentStatus,
  referralPriceInr,
}: ReferralCardProps) {
  const label = status.charAt(0).toUpperCase() + status.slice(1);
  const variant = statusVariantMap[status] ?? "secondary";

  return (
    <Card className="transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-surface-md">
      <CardContent className="space-y-3 pt-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="inline-flex items-center gap-1.5 font-medium">
              <User className="h-4 w-4 text-muted-foreground" />
              {name}
            </p>
            {email ? (
              <p className="mt-1 inline-flex items-center gap-1.5 text-sm text-muted-foreground">
                <Mail className="h-3.5 w-3.5" />
                {email}
              </p>
            ) : null}
          </div>
          <Badge variant={variant}>{label}</Badge>
        </div>

        {note ? <p className="text-sm text-muted-foreground">{note}</p> : null}
        {(paymentStatus || referralPriceInr != null) ? (
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            {paymentStatus ? <Badge variant="outline">Payment: {paymentStatus}</Badge> : null}
            {referralPriceInr != null ? <Badge variant="secondary">INR {referralPriceInr}</Badge> : null}
          </div>
        ) : null}
        {lastContactAt ? (
          <p className="text-xs text-muted-foreground">
            Last contact: {new Date(lastContactAt).toLocaleDateString()}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

export const ReferralCard = memo(ReferralCardComponent);
