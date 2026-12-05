import { Outlet } from "react-router-dom";
import { Sidebar, MobileTopbar } from "@/layouts/Sidebar";
import { CommandPalette } from "@/components/CommandPalette";
import { Toaster } from "@/components/ui/Toaster";

export function AppShell() {
  return (
    <div className="min-h-full">
      <Sidebar />
      <div className="lg:pl-[248px]">
        <MobileTopbar />
        <main className="mx-auto w-full max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
      <CommandPalette />
      <Toaster />
    </div>
  );
}
