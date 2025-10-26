"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import LoginForm from "@/components/auth/LoginForm";

export default function LoginPage() {
  const { isAuthenticated, isLoading, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isAuthenticated && user) {
      // Role-based redirection
      switch (user.role) {
        case 'super_admin':
        case 'system_admin':
          router.push("/dashboard");
          break;
        case 'network_operator':
          router.push("/dashboard/network");
          break;
        case 'maintenance_technician':
          router.push("/dashboard/maintenance");
          break;
        case 'analyst':
          router.push("/dashboard/analytics");
          break;
        case 'customer_service':
          router.push("/dashboard/customers");
          break;
        case 'viewer':
        default:
          router.push("/dashboard");
          break;
      }
    }
  }, [isAuthenticated, user, router]);

  const handleLoginSuccess = () => {
    // Redirection is now handled in useEffect based on user role
  };

  if (isLoading) {
    return (
      <div className="theme-dark-bg min-h-screen flex items-center justify-center">
        <div className="loading-spinner"></div>
      </div>
    );
  }

  if (isAuthenticated) {
    return null; // Will redirect to dashboard
  }

  return (
    <div className="theme-dark-bg min-h-screen flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-md w-full space-y-8">
        <div className="text-center">
          <div className="mx-auto h-12 w-auto flex items-center justify-center mb-6">
            <div className="text-4xl font-bold theme-text-gradient">EDG-IA</div>
          </div>
          <h2 className="mt-6 text-center text-3xl font-extrabold text-white">
            Sign in to your account
          </h2>
          <p className="mt-2 text-center text-sm text-gray-400">
            Électricité de Guinée - Smart Metering Dashboard
          </p>
        </div>
        
        <div className="theme-card-glass p-8">
          <LoginForm onLoginSuccess={handleLoginSuccess} />
        </div>
      </div>
    </div>
  );
}
