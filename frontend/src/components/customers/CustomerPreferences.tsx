"use client";

import { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';
import type { CustomerPreferences, CustomerPreferencesUpdateRequest } from '@/types';

interface CustomerPreferencesProps {
  customerId: string;
  onSuccess?: () => void;
  onCancel?: () => void;
}

export default function CustomerPreferencesComponent({
  customerId,
  onSuccess,
  onCancel
}: CustomerPreferencesProps) {
  const [preferences, setPreferences] = useState<CustomerPreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPreferences();
  }, [customerId]);

  const fetchPreferences = async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await apiClient.getCustomerPreferences(customerId);

      if (response.error) {
        setError(response.error);
      } else {
        setPreferences(response.data as CustomerPreferences);
      }
    } catch (err) {
      setError('Failed to load customer preferences');
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    if (!preferences) return;

    setSaving(true);
    setError(null);

    try {
      const updateData: CustomerPreferencesUpdateRequest = {
        preferred_language: preferences.preferred_language,
        timezone: preferences.timezone,
        sms_enabled: preferences.sms_enabled,
        email_enabled: preferences.email_enabled,
        push_enabled: preferences.push_enabled,
        voice_enabled: preferences.voice_enabled,
        consumption_alerts: preferences.consumption_alerts,
        billing_alerts: preferences.billing_alerts,
        maintenance_alerts: preferences.maintenance_alerts,
        fraud_alerts: preferences.fraud_alerts,
        outage_alerts: preferences.outage_alerts,
        quiet_hours_start: preferences.quiet_hours_start,
        quiet_hours_end: preferences.quiet_hours_end,
        marketing_consent: preferences.marketing_consent,
        data_sharing_consent: preferences.data_sharing_consent,
        high_consumption_threshold: preferences.high_consumption_threshold,
        unusual_pattern_sensitivity: preferences.unusual_pattern_sensitivity,
      };

      const response = await apiClient.updateCustomerPreferences(customerId, updateData);

      if (response.error) {
        setError(response.error);
      } else {
        onSuccess?.();
      }
    } catch (err) {
      setError('Failed to update preferences');
    } finally {
      setSaving(false);
    }
  };

  const updatePreference = (field: keyof CustomerPreferences, value: any) => {
    if (!preferences) return;
    setPreferences({ ...preferences, [field]: value });
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error && !preferences) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-md p-4">
        <div className="text-red-800">{error}</div>
        <button
          onClick={fetchPreferences}
          className="mt-2 text-sm text-red-600 hover:text-red-800"
        >
          Try again
        </button>
      </div>
    );
  }

  if (!preferences) return null;

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-lg shadow-sm border">
        <div className="mb-6">
          <h3 className="text-lg font-semibold text-gray-900">Customer Preferences</h3>
          <p className="text-gray-600">Manage notification and communication preferences</p>
        </div>

        {error && (
          <div className="mb-4 bg-red-50 border border-red-200 rounded-md p-4">
            <div className="text-red-800">{error}</div>
          </div>
        )}

        <div className="space-y-6">
          {/* Basic Preferences */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Preferred Language
              </label>
              <select
                value={preferences.preferred_language}
                onChange={(e) => updatePreference('preferred_language', e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="en">English</option>
                <option value="fr">French</option>
                <option value="es">Spanish</option>
                <option value="pt">Portuguese</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Timezone
              </label>
              <select
                value={preferences.timezone}
                onChange={(e) => updatePreference('timezone', e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="Africa/Conakry">Africa/Conakry (GMT)</option>
                <option value="UTC">UTC</option>
                <option value="America/New_York">Eastern Time</option>
                <option value="Europe/London">London</option>
              </select>
            </div>
          </div>

          {/* Communication Channels */}
          <div>
            <h4 className="text-md font-semibold text-gray-900 mb-3">Communication Channels</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="sms_enabled"
                  checked={preferences.sms_enabled}
                  onChange={(e) => updatePreference('sms_enabled', e.target.checked)}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="sms_enabled" className="ml-2 text-sm text-gray-700">
                  SMS Notifications
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="email_enabled"
                  checked={preferences.email_enabled}
                  onChange={(e) => updatePreference('email_enabled', e.target.checked)}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="email_enabled" className="ml-2 text-sm text-gray-700">
                  Email Notifications
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="push_enabled"
                  checked={preferences.push_enabled}
                  onChange={(e) => updatePreference('push_enabled', e.target.checked)}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="push_enabled" className="ml-2 text-sm text-gray-700">
                  Push Notifications
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="voice_enabled"
                  checked={preferences.voice_enabled}
                  onChange={(e) => updatePreference('voice_enabled', e.target.checked)}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="voice_enabled" className="ml-2 text-sm text-gray-700">
                  Voice Notifications
                </label>
              </div>
            </div>
          </div>

          {/* Alert Frequencies */}
          <div>
            <h4 className="text-md font-semibold text-gray-900 mb-3">Alert Frequencies</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Consumption Alerts
                </label>
                <select
                  value={preferences.consumption_alerts}
                  onChange={(e) => updatePreference('consumption_alerts', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="immediate">Immediate</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Billing Alerts
                </label>
                <select
                  value={preferences.billing_alerts}
                  onChange={(e) => updatePreference('billing_alerts', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="immediate">Immediate</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Maintenance Alerts
                </label>
                <select
                  value={preferences.maintenance_alerts}
                  onChange={(e) => updatePreference('maintenance_alerts', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="immediate">Immediate</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Fraud Alerts
                </label>
                <select
                  value={preferences.fraud_alerts}
                  onChange={(e) => updatePreference('fraud_alerts', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="immediate">Immediate</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Outage Alerts
                </label>
                <select
                  value={preferences.outage_alerts}
                  onChange={(e) => updatePreference('outage_alerts', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="immediate">Immediate</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
            </div>
          </div>

          {/* Quiet Hours */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Quiet Hours Start
              </label>
              <input
                type="time"
                value={preferences.quiet_hours_start || ''}
                onChange={(e) => updatePreference('quiet_hours_start', e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Quiet Hours End
              </label>
              <input
                type="time"
                value={preferences.quiet_hours_end || ''}
                onChange={(e) => updatePreference('quiet_hours_end', e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {/* Consents and Thresholds */}
          <div className="space-y-4">
            <div className="flex items-center">
              <input
                type="checkbox"
                id="marketing_consent"
                checked={preferences.marketing_consent}
                onChange={(e) => updatePreference('marketing_consent', e.target.checked)}
                className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
              />
              <label htmlFor="marketing_consent" className="ml-2 text-sm text-gray-700">
                Marketing Consent
              </label>
            </div>
            <div className="flex items-center">
              <input
                type="checkbox"
                id="data_sharing_consent"
                checked={preferences.data_sharing_consent}
                onChange={(e) => updatePreference('data_sharing_consent', e.target.checked)}
                className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
              />
              <label htmlFor="data_sharing_consent" className="ml-2 text-sm text-gray-700">
                Data Sharing Consent
              </label>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                High Consumption Threshold (kWh)
              </label>
              <input
                type="number"
                value={preferences.high_consumption_threshold || ''}
                onChange={(e) => updatePreference('high_consumption_threshold', parseFloat(e.target.value) || undefined)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Unusual Pattern Sensitivity (0-1)
              </label>
              <input
                type="number"
                min="0"
                max="1"
                step="0.1"
                value={preferences.unusual_pattern_sensitivity}
                onChange={(e) => updatePreference('unusual_pattern_sensitivity', parseFloat(e.target.value))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end space-x-3 pt-6 border-t mt-6">
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Cancel
            </button>
          )}
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </div>
      </div>
    </div>
  );
}