/**
 * Route guard redirecting unauthenticated users to `/login`.
 */

"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useApp } from "@/context/app-context";
import { LoadingSkeleton } from "@/components/ui/states";

/**
 * Protect client routes that require an authenticated Knowledge Hub session.
 *
 * @param props.children - Protected page content.
 */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { user, authLoading } = useApp();

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  if (authLoading || !user) {
    return (
      <div className="mx-auto max-w-4xl p-8">
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  return <>{children}</>;
}
