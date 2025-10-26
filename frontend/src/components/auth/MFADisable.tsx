"use client";

import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { apiClient } from "@/lib/api";

interface MFADisableProps {
  onDisableComplete: () => void;
  onCancel: () => void;
}

export default function MFADisable({ onDisableComplete, onCancel }: MFADisableProps) {
  const { user } = useAuth();
  const [password, setPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const handleDisableMFA = async () => {
    if (!password.trim()) {
      setError("Please enter your password");
      return;
    }
    if (!mfaCode.trim()) {
      setError("Please enter the MFA code");
      return;
    }

    setIsLoading(true);
    setError("");

    try {
      const response = await apiClient.disableMFA(password, mfaCode);
      if (response.error) {
        throw new Error(response.error);
      }
      onDisableComplete();
    } catch (err: any) {
      setError(err.message || "Failed to disable MFA");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto p-6 bg-white rounded-lg shadow-lg">
      <h2 className="text-2xl font-bold text-center mb-6">Disable Multi-Factor Authentication</h2>

      <div className="space-y-4">
        <div>
          <label htmlFor="password" className="block text-sm font-medium text-gray-700 mb-2">
            Enter your password
          </label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            placeholder="Your password"
          />
        </div>

        <div>
          <label htmlFor="mfaCode" className="block text-sm font-medium text-gray-700 mb-2">
            Enter the 6-digit code from your authenticator app
          </label>
          <input
            id="mfaCode"
            type="text"
            value={mfaCode}
            onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-center text-lg tracking-widest"
            placeholder="000000"
            maxLength={6}
          />
        </div>

        {error && (
          <div className="text-red-600 text-sm text-center">{error}</div>
        )}

        <div className="bg-yellow-50 border border-yellow-200 rounded p-3">
          <p className="text-sm text-yellow-800">
            <strong>Warning:</strong> Disabling MFA will make your account less secure. You will no longer be required to provide a second factor when signing in.
          </p>
        </div>

        <div className="flex space-x-3">
          <button
            onClick={handleDisableMFA}
            disabled={isLoading}
            className="flex-1 bg-red-600 text-white py-2 px-4 rounded-md hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? "Disabling..." : "Disable MFA"}
          </button>
          <button
            onClick={onCancel}
            className="flex-1 bg-gray-600 text-white py-2 px-4 rounded-md hover:bg-gray-700"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}