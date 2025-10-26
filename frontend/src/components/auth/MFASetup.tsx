"use client";

import { useState, useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { apiClient } from "@/lib/api";
import { MFASetupResponse } from "@/types";

interface MFASetupProps {
  onSetupComplete: () => void;
  onCancel: () => void;
}

export default function MFASetup({ onSetupComplete, onCancel }: MFASetupProps) {
  const { user } = useAuth();
  const [setupData, setSetupData] = useState<MFASetupResponse | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [showBackupCodes, setShowBackupCodes] = useState(false);

  useEffect(() => {
    const setupMFA = async () => {
      setIsLoading(true);
      try {
        const response = await apiClient.setupMFA();
        if (response.data) {
          setSetupData(response.data as MFASetupResponse);
        } else {
          throw new Error("Failed to setup MFA");
        }
      } catch (err: any) {
        setError(err.message || "Failed to setup MFA");
      } finally {
        setIsLoading(false);
      }
    };

    setupMFA();
  }, []);

  const handleEnableMFA = async () => {
    if (!mfaCode.trim()) {
      setError("Please enter the MFA code");
      return;
    }

    setIsLoading(true);
    setError("");

    try {
      const response = await apiClient.enableMFA(mfaCode);
      if (response.error) {
        throw new Error(response.error);
      }
      onSetupComplete();
    } catch (err: any) {
      setError(err.message || "Failed to enable MFA");
    } finally {
      setIsLoading(false);
    }
  };

  if (isLoading && !setupData) {
    return (
      <div className="flex items-center justify-center p-8">
        <div className="loading-spinner"></div>
        <span className="ml-2">Setting up MFA...</span>
      </div>
    );
  }

  if (!setupData) {
    return (
      <div className="p-6">
        <div className="text-center">
          <p className="text-red-600">{error || "Failed to load MFA setup"}</p>
          <button
            onClick={onCancel}
            className="mt-4 px-4 py-2 bg-gray-600 text-white rounded hover:bg-gray-700"
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-md mx-auto p-6 bg-white rounded-lg shadow-lg">
      <h2 className="text-2xl font-bold text-center mb-6">Setup Multi-Factor Authentication</h2>

      <div className="space-y-6">
        <div className="text-center">
          <p className="text-gray-600 mb-4">
            Scan the QR code below with your authenticator app (Google Authenticator, Authy, etc.)
          </p>

          {setupData.qr_code_url && (
            <div className="flex justify-center mb-4">
              <img
                src={setupData.qr_code_url}
                alt="MFA QR Code"
                className="border border-gray-300 rounded"
              />
            </div>
          )}

          <div className="text-sm text-gray-500 mb-4">
            <p>Can't scan? Enter this code manually:</p>
            <p className="font-mono bg-gray-100 p-2 rounded mt-1 break-all">
              {setupData.secret}
            </p>
          </div>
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

        <div className="flex space-x-3">
          <button
            onClick={handleEnableMFA}
            disabled={isLoading || mfaCode.length !== 6}
            className="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? "Enabling..." : "Enable MFA"}
          </button>
          <button
            onClick={onCancel}
            className="flex-1 bg-gray-600 text-white py-2 px-4 rounded-md hover:bg-gray-700"
          >
            Cancel
          </button>
        </div>

        <div className="border-t pt-4">
          <button
            onClick={() => setShowBackupCodes(!showBackupCodes)}
            className="text-sm text-blue-600 hover:text-blue-800"
          >
            {showBackupCodes ? "Hide" : "Show"} Backup Codes
          </button>

          {showBackupCodes && (
            <div className="mt-2 p-3 bg-yellow-50 border border-yellow-200 rounded">
              <p className="text-sm text-yellow-800 mb-2">
                Save these backup codes in a safe place. You can use them to access your account if you lose your authenticator device.
              </p>
              <div className="grid grid-cols-2 gap-2 font-mono text-sm">
                {setupData.backup_codes.map((code, index) => (
                  <div key={index} className="bg-white p-1 rounded border text-center">
                    {code}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}