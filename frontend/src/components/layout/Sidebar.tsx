"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import {
  HomeIcon,
  ChartBarIcon,
  ExclamationTriangleIcon,
  ShieldExclamationIcon,
  WrenchScrewdriverIcon,
  UsersIcon,
  CogIcon,
  BoltIcon,
  UserGroupIcon,
  CpuChipIcon,
  ServerStackIcon
} from "@heroicons/react/24/outline";

const navigation = [
  { name: "Dashboard", href: "/dashboard", icon: HomeIcon },
  { name: "Network Monitoring", href: "/dashboard/network", icon: BoltIcon },
  { name: "System Monitoring", href: "/dashboard/monitoring", icon: ServerStackIcon },
  { name: "Meter Data", href: "/dashboard/meters", icon: CpuChipIcon },
  { name: "Analytics", href: "/dashboard/analytics", icon: ChartBarIcon },
  { name: "Alerts", href: "/dashboard/alerts", icon: ExclamationTriangleIcon },
  { name: "Fraud Detection", href: "/dashboard/fraud", icon: ShieldExclamationIcon },
  { name: "Maintenance", href: "/dashboard/maintenance", icon: WrenchScrewdriverIcon },
  { name: "Customers", href: "/dashboard/customers", icon: UsersIcon },
  { name: "Settings", href: "/dashboard/settings", icon: CogIcon },
];

const adminNavigation = [
  { name: "User Management", href: "/dashboard/users", icon: UserGroupIcon },
];

export default function Sidebar() {
  const { user } = useAuth();
  const pathname = usePathname();

  const isAdmin = user?.role === 'super_admin' || user?.role === 'system_admin';

  return (
    <div className="dashboard-sidebar">
      <div className="flex items-center justify-center h-16 px-4 border-b border-slate-700">
        <div className="flex items-center">
          <BoltIcon className="h-8 w-8 text-blue-400" />
          <span className="ml-2 text-xl font-bold text-white">EDG-IA</span>
        </div>
      </div>
      
      <nav className="mt-8 px-4">
        <ul className="space-y-2">
          {navigation.map((item) => {
            const isActive = pathname === item.href;
            return (
              <li key={item.name}>
                <Link
                  href={item.href}
                  className={`
                    group flex items-center px-3 py-2 text-sm font-medium rounded-md transition-colors
                    ${isActive 
                      ? "bg-gray-800 text-white" 
                      : "text-gray-300 hover:bg-gray-800 hover:text-white"
                    }
                  `}
                >
                  <item.icon 
                    className={`
                      mr-3 h-5 w-5 flex-shrink-0
                      ${isActive ? "text-white" : "text-gray-400 group-hover:text-white"}
                    `}
                  />
                  {item.name}
                </Link>
              </li>
            );
          })}

          {isAdmin && (
            <>
              <li className="pt-4">
                <div className="px-3 py-2 text-xs font-semibold text-gray-400 uppercase tracking-wider">
                  Administration
                </div>
              </li>
              {adminNavigation.map((item) => {
                const isActive = pathname === item.href;
                return (
                  <li key={item.name}>
                    <Link
                      href={item.href}
                      className={`
                        group flex items-center px-3 py-2 text-sm font-medium rounded-md transition-colors
                        ${isActive 
                          ? "bg-gray-800 text-white" 
                          : "text-gray-300 hover:bg-gray-800 hover:text-white"
                        }
                      `}
                    >
                      <item.icon 
                        className={`mr-3 h-5 w-5 flex-shrink-0 ${isActive ? "text-white" : "text-gray-400 group-hover:text-white"}`}
                      />
                      {item.name}
                    </Link>
                  </li>
                );
              })}
            </>
          )}
        </ul>
      </nav>

      <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-gray-700">
        <div className="text-xs text-gray-400 text-center">
          <p>EDG-IA System v1.0.0</p>
          <p>Électricité de Guinée</p>
        </div>
      </div>
    </div>
  );
}