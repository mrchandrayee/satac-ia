"use client";

import Link from "next/link";
import {
  BoltIcon,
  EnvelopeIcon,
  PhoneIcon,
  MapPinIcon,
  GlobeAltIcon,
} from "@heroicons/react/24/outline";

export default function Footer() {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="bg-slate-800 text-gray-300 border-t border-slate-700">
      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Main Footer Content */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 mb-8">
          {/* Company Info */}
          <div>
            <div className="flex items-center mb-4">
              <BoltIcon className="h-8 w-8 text-blue-400" />
              <span className="ml-2 text-xl font-bold text-white">EDG-IA</span>
            </div>
            <p className="text-sm text-gray-400 leading-relaxed">
              Smart metering and AI-powered energy management system for
              Électricité de Guinée. Transforming energy distribution through
              intelligent analytics.
            </p>
          </div>

          {/* Quick Links */}
          <div>
            <h3 className="text-white font-semibold mb-4">Quick Links</h3>
            <ul className="space-y-2">
              <li>
                <Link
                  href="/dashboard"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Dashboard
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/network"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Network Monitoring
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/analytics"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Analytics
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/alerts"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Alerts & Notifications
                </Link>
              </li>
            </ul>
          </div>

          {/* Support */}
          <div>
            <h3 className="text-white font-semibold mb-4">Support</h3>
            <ul className="space-y-2">
              <li>
                <Link
                  href="/dashboard/settings"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Settings
                </Link>
              </li>
              <li>
                <a
                  href="#"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  Documentation
                </a>
              </li>
              <li>
                <a
                  href="#"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  API Reference
                </a>
              </li>
              <li>
                <a
                  href="#"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  System Status
                </a>
              </li>
            </ul>
          </div>

          {/* Contact Info */}
          <div>
            <h3 className="text-white font-semibold mb-4">Contact</h3>
            <ul className="space-y-3">
              <li className="flex items-start">
                <MapPinIcon className="h-5 w-5 text-blue-400 mr-2 flex-shrink-0 mt-0.5" />
                <span className="text-sm">
                  Conakry, République de Guinée
                </span>
              </li>
              <li className="flex items-center">
                <PhoneIcon className="h-5 w-5 text-blue-400 mr-2 flex-shrink-0" />
                <span className="text-sm">+224 XXX XX XX XX</span>
              </li>
              <li className="flex items-center">
                <EnvelopeIcon className="h-5 w-5 text-blue-400 mr-2 flex-shrink-0" />
                <a
                  href="mailto:support@edg.gov.gn"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  support@edg.gov.gn
                </a>
              </li>
              <li className="flex items-center">
                <GlobeAltIcon className="h-5 w-5 text-blue-400 mr-2 flex-shrink-0" />
                <a
                  href="https://edg.gov.gn"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm hover:text-blue-400 transition-colors"
                >
                  www.edg.gov.gn
                </a>
              </li>
            </ul>
          </div>
        </div>

        {/* Bottom Bar */}
        <div className="pt-6 border-t border-slate-700">
          <div className="flex flex-col md:flex-row justify-between items-center">
            <div className="text-sm text-gray-400 mb-4 md:mb-0">
              © {currentYear} Électricité de Guinée. All rights reserved.
            </div>
            <div className="flex items-center space-x-6 text-sm">
              <a
                href="#"
                className="text-gray-400 hover:text-blue-400 transition-colors"
              >
                Privacy Policy
              </a>
              <a
                href="#"
                className="text-gray-400 hover:text-blue-400 transition-colors"
              >
                Terms of Service
              </a>
              <a
                href="#"
                className="text-gray-400 hover:text-blue-400 transition-colors"
              >
                Security
              </a>
            </div>
          </div>
          
          {/* System Version Info */}
          <div className="mt-4 text-center">
            <p className="text-xs text-gray-500">
              EDG-IA System v1.0.0 | Powered by AI and Advanced Analytics
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
}
