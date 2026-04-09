"use client";

import { useCallback, useMemo, useState } from "react";
import { Loader2, Plus } from "lucide-react";

import { ReferralCard } from "@/components/referral/referral-card";
import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useCreateReferral, useReferrals, useUpdateReferralStatus } from "@/hooks/useReferrals";

const referralStatuses = ["requested", "replied", "agreed", "referred", "rejected"] as const;

const suggestionContacts: Record<string, string[]> = {
  google: ["Engineering Manager", "Senior Recruiter", "Product Lead"],
  microsoft: ["Talent Partner", "Software Architect", "Team Manager"],
  amazon: ["Hiring Manager", "SDE Recruiter", "Program Owner"],
  meta: ["Technical Recruiter", "Staff Engineer", "Org Manager"],
};

export default function ReferralsPage() {
  const [open, setOpen] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [companyInput, setCompanyInput] = useState("");
  const [formData, setFormData] = useState({
    jobId: "",
    company: "",
    contactName: "",
    contactEmail: "",
    contactLink: "",
  });

  const { data: referrals, isLoading } = useReferrals();
  const { mutate: createReferral, isPending: isCreating } = useCreateReferral();
  const { mutate: updateReferralStatus } = useUpdateReferralStatus();

  const filteredReferrals = useMemo(() => {
    const list = referrals || [];
    if (statusFilter === "all") return list;
    return list.filter((item: { status: string }) => item.status === statusFilter);
  }, [referrals, statusFilter]);

  const suggestionKey = companyInput.trim().toLowerCase();
  const suggestions = useMemo(
    () => suggestionContacts[suggestionKey] ?? ["Team member", "Current employee", "University alumni"],
    [suggestionKey]
  );

  const handleCreateReferral = useCallback(() => {
    if (!formData.jobId || !formData.contactName) return;

    createReferral(
      {
        jobId: formData.jobId,
        contactName: formData.contactName,
        contactEmail: formData.contactEmail || undefined,
        contactLink: formData.contactLink || undefined,
      },
      {
        onSuccess: () => {
          setOpen(false);
          setFormData({
            jobId: "",
            company: "",
            contactName: "",
            contactEmail: "",
            contactLink: "",
          });
        },
      }
    );
  }, [createReferral, formData]);

  return (
    <PageContainer className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="section-heading">Referral Tracker</h1>
          <p className="section-subtitle">Track contacts, statuses, and follow-up readiness in one place.</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          Add referral
        </Button>
      </section>

      <section className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Referral Pipeline</CardTitle>
            <CardDescription>Update statuses and keep outreach momentum.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <Input
                className="max-w-xs"
                placeholder="Company focus (e.g. Google)"
                value={companyInput}
                onChange={(event) => setCompanyInput(event.target.value)}
              />
              <Select value={statusFilter} onValueChange={setStatusFilter}>
                <SelectTrigger className="w-48">
                  <SelectValue placeholder="Filter status" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All statuses</SelectItem>
                  {referralStatuses.map((status) => (
                    <SelectItem key={status} value={status}>
                      {status.charAt(0).toUpperCase() + status.slice(1)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {isLoading ? (
              <div className="grid gap-3 md:grid-cols-2">
                {Array.from({ length: 4 }).map((_, idx) => (
                  <Skeleton key={idx} className="h-36" />
                ))}
              </div>
            ) : filteredReferrals.length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-muted-foreground">
                  No referrals match this filter.
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {filteredReferrals.map(
                  (referral: {
                    id: string;
                    contact_name: string;
                    contact_email?: string;
                    status: string;
                    payment_status?: string;
                    referral_price_inr?: number;
                    notes?: string;
                    last_contact_at?: string;
                  }) => (
                    <div key={referral.id} className="space-y-2">
                      <ReferralCard
                        name={referral.contact_name}
                        email={referral.contact_email}
                        status={referral.status}
                        paymentStatus={referral.payment_status}
                        referralPriceInr={referral.referral_price_inr}
                        note={referral.notes}
                        lastContactAt={referral.last_contact_at}
                      />
                      <Select
                        value={referral.status}
                        onValueChange={(nextStatus) =>
                          updateReferralStatus({ id: referral.id, status: nextStatus })
                        }
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {referralStatuses.map((status) => (
                            <SelectItem key={status} value={status}>
                              {status.charAt(0).toUpperCase() + status.slice(1)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  )
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Suggested Contacts</CardTitle>
            <CardDescription>Quick outreach targets based on company focus.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-xs text-muted-foreground">
              {companyInput
                ? `Suggestions for ${companyInput}`
                : "Type a company in the filter to tailor suggestions."}
            </p>
            {suggestions.map((suggestion) => (
              <div key={suggestion} className="rounded-lg border bg-muted/40 px-3 py-2">
                <p className="text-sm font-medium">{suggestion}</p>
                <Badge variant="outline" className="mt-1">
                  Candidate contact
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add referral contact</DialogTitle>
            <DialogDescription>Add a person who can support your application process.</DialogDescription>
          </DialogHeader>

          <div className="space-y-3">
            <Input
              placeholder="Job ID (required)"
              value={formData.jobId}
              onChange={(event) => setFormData((prev) => ({ ...prev, jobId: event.target.value }))}
            />
            <Input
              placeholder="Company"
              value={formData.company}
              onChange={(event) => setFormData((prev) => ({ ...prev, company: event.target.value }))}
            />
            <Input
              placeholder="Contact name (required)"
              value={formData.contactName}
              onChange={(event) => setFormData((prev) => ({ ...prev, contactName: event.target.value }))}
            />
            <Input
              placeholder="Contact email"
              type="email"
              value={formData.contactEmail}
              onChange={(event) => setFormData((prev) => ({ ...prev, contactEmail: event.target.value }))}
            />
            <Input
              placeholder="LinkedIn or profile URL"
              value={formData.contactLink}
              onChange={(event) => setFormData((prev) => ({ ...prev, contactLink: event.target.value }))}
            />
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleCreateReferral} disabled={!formData.jobId || !formData.contactName || isCreating}>
              {isCreating ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              Save referral
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}
