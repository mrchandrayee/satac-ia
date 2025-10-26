"use client";

import React from 'react';
import { useRouter } from 'next/navigation';
import PublicHeader from '@/components/layout/PublicHeader';
import PublicFooter from '@/components/layout/PublicFooter';

export default function ThemeShowcase() {
  const router = useRouter();

  return (
    <div className="theme-dark-bg min-h-screen">
      {/* Navigation Bar */}
      <PublicHeader />

      {/* Hero Section */}
      <section className="theme-hero relative z-10 pt-32">
        <div className="max-w-7xl mx-auto text-center">
          {/* Badge */}
          <div className="mb-6 animate-slide-up">
            <span className="theme-badge">AI-POWERED SMART METERING</span>
          </div>

          {/* Main Heading */}
          <h1 className="text-5xl md:text-6xl lg:text-7xl font-bold mb-6 animate-fade-in">
            <span className="text-white">
              Revolutionizing Energy
            </span>
            <br />
            <span className="theme-text-gradient">
              Management in Guinea
            </span>
            <br />
            <span className="text-white">
              with AI & IoT
            </span>
          </h1>

          {/* Subtitle */}
          <p className="text-xl text-gray-300 mb-8 max-w-3xl mx-auto">
            Advanced smart metering platform with predictive maintenance, fraud detection, 
            and real-time monitoring for Électricité de Guinée
          </p>

          {/* CTA Buttons */}
          <div className="flex gap-4 justify-center flex-wrap">
            <button 
              onClick={() => router.push('/dashboard')}
              className="theme-btn-primary"
            >
              Access Dashboard
            </button>
            <button className="theme-btn-secondary">
              Watch Demo
            </button>
          </div>

          {/* Decorative Elements */}
          <div className="absolute top-20 right-10 w-64 h-64 bg-theme-neon-pink/20 rounded-full blur-3xl animate-pulse-slow"></div>
          <div className="absolute bottom-20 left-10 w-64 h-64 bg-theme-neon-purple/20 rounded-full blur-3xl animate-pulse-slow" style={{animationDelay: '1s'}}></div>
        </div>
      </section>

      {/* Key Features Section */}
      <section id="features" className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-4xl md:text-5xl font-bold text-center mb-4">
            <span className="text-white">POWERFUL </span>
            <span className="theme-text-gradient">FEATURES</span>
          </h2>
          <p className="text-center text-gray-400 mb-16 max-w-2xl mx-auto">
            Comprehensive smart metering solution powered by cutting-edge technology
          </p>

          <div className="grid md:grid-cols-3 gap-8 mt-12">
            {/* Real-Time Monitoring */}
            <div className="theme-pricing-card group">
              <div className="flex justify-between items-start mb-4">
                <div>
                  <span className="theme-badge">CORE FEATURE</span>
                  <h3 className="text-2xl font-bold text-white mt-3">Real-Time Monitoring</h3>
                </div>
              </div>
              
              <div className="mb-6">
                <div className="text-6xl mb-4">📊</div>
                <p className="text-gray-300">
                  Live energy consumption tracking with instant alerts and anomaly detection
                </p>
              </div>

              <ul className="space-y-3 mb-8">
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Live Dashboard
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Instant Alerts
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Historical Analytics
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Custom Reports
                </li>
              </ul>

              <button 
                onClick={() => router.push('/dashboard/meters')}
                className="theme-btn-primary w-full"
              >
                View Meters
              </button>
            </div>

            {/* Predictive Maintenance */}
            <div className="theme-pricing-card group">
              <div className="flex justify-between items-start mb-4">
                <div>
                  <span className="theme-badge bg-gradient-purple">AI-POWERED</span>
                  <h3 className="text-2xl font-bold text-white mt-3">Predictive Maintenance</h3>
                </div>
              </div>
              
              <div className="mb-6">
                <div className="text-6xl mb-4">🤖</div>
                <p className="text-gray-300">
                  AI algorithms predict equipment failures before they occur
                </p>
              </div>

              <ul className="space-y-3 mb-8">
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Failure Prediction
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Maintenance Scheduling
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Cost Optimization
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Equipment Lifecycle
                </li>
              </ul>

              <button 
                onClick={() => router.push('/dashboard/maintenance')}
                className="theme-btn-primary w-full"
              >
                View Maintenance
              </button>
            </div>

            {/* Fraud Detection */}
            <div className="theme-pricing-card group">
              <div className="flex justify-between items-start mb-4">
                <div>
                  <span className="theme-badge bg-gradient-cyan">SECURITY</span>
                  <h3 className="text-2xl font-bold text-white mt-3">Fraud Detection</h3>
                </div>
              </div>
              
              <div className="mb-6">
                <div className="text-6xl mb-4">🛡️</div>
                <p className="text-gray-300">
                  Advanced anomaly detection to identify energy theft and tampering
                </p>
              </div>

              <ul className="space-y-3 mb-8">
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Pattern Analysis
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Anomaly Detection
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Alert System
                </li>
                <li className="flex items-center gap-2 text-gray-300">
                  <span className="text-theme-neon-green">✓</span> Case Management
                </li>
              </ul>

              <button 
                onClick={() => router.push('/dashboard/alerts')}
                className="theme-btn-primary w-full"
              >
                View Alerts
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Technology Stack Section */}
      <section id="technology" className="py-20 px-4 bg-gradient-to-b from-transparent to-theme-dark-secondary/50">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-4xl md:text-5xl font-bold text-center mb-16">
            <span className="text-white">Technology </span>
            <span className="theme-text-gradient">Stack</span>
          </h2>

          <div className="grid md:grid-cols-3 gap-8">
            {/* IoT Integration */}
            <div className="theme-icon-card">
              <div className="w-16 h-16 bg-white/10 rounded-2xl flex items-center justify-center mb-4">
                <span className="text-4xl">�</span>
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">IoT Integration</h3>
              <p className="text-gray-100 text-center">
                Real-time data collection from smart meters via RabbitMQ message queues
              </p>
            </div>

            {/* AI & Machine Learning */}
            <div className="theme-icon-card" style={{background: 'linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%)'}}>
              <div className="w-16 h-16 bg-white/10 rounded-2xl flex items-center justify-center mb-4">
                <span className="text-4xl">🧠</span>
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">AI & Machine Learning</h3>
              <p className="text-gray-100 text-center">
                Advanced algorithms for predictive maintenance and fraud detection
              </p>
            </div>

            {/* Cloud Infrastructure */}
            <div className="theme-icon-card" style={{background: 'linear-gradient(135deg, #fb923c 0%, #f59e0b 100%)'}}>
              <div className="w-16 h-16 bg-white/10 rounded-2xl flex items-center justify-center mb-4">
                <span className="text-4xl">☁️</span>
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">Cloud Infrastructure</h3>
              <p className="text-gray-100 text-center">
                Scalable architecture with Redis caching and MongoDB databases
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Solutions Section */}
      <section id="solutions" className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-4xl font-bold text-center mb-16">
            <span className="text-white">Complete </span>
            <span className="theme-text-gradient">Solutions</span>
          </h2>

          <div className="grid md:grid-cols-4 gap-6">
            <div className="theme-card-glass p-6 text-center">
              <div className="text-5xl mb-4">📈</div>
              <h3 className="text-xl font-bold text-white mb-2">Analytics & Insights</h3>
              <p className="text-gray-300 text-sm">
                Comprehensive data analysis and visualization
              </p>
            </div>

            <div className="theme-card-glass p-6 text-center">
              <div className="text-5xl mb-4">🔔</div>
              <h3 className="text-xl font-bold text-white mb-2">Smart Alerts</h3>
              <p className="text-gray-300 text-sm">
                Real-time notifications for critical events
              </p>
            </div>

            <div className="theme-card-glass p-6 text-center">
              <div className="text-5xl mb-4">�</div>
              <h3 className="text-xl font-bold text-white mb-2">Customer Management</h3>
              <p className="text-gray-300 text-sm">
                Comprehensive customer profiles and preferences
              </p>
            </div>

            <div className="theme-card-glass p-6 text-center">
              <div className="text-5xl mb-4">💳</div>
              <h3 className="text-xl font-bold text-white mb-2">Billing Integration</h3>
              <p className="text-gray-300 text-sm">
                Automated billing based on consumption
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Statistics Section */}
      <section className="py-20 px-4 bg-gradient-to-b from-theme-dark-secondary/50 to-transparent">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-4xl font-bold text-center mb-4">
            <span className="text-white">Platform </span>
            <span className="theme-text-gradient">Statistics</span>
          </h2>
          <p className="text-center text-gray-400 mb-16">
            Real-time insights from EDG-IA Smart Metering Platform
          </p>

          <div className="grid md:grid-cols-3 gap-6">
            <div className="theme-testimonial text-center">
              <div className="text-5xl font-bold theme-text-gradient mb-2">50,000+</div>
              <p className="text-gray-300 text-xl font-semibold mb-2">Smart Meters</p>
              <p className="text-gray-400 text-sm">
                Connected and monitored across Guinea
              </p>
            </div>

            <div className="theme-testimonial text-center">
              <div className="text-5xl font-bold theme-text-gradient mb-2">99.9%</div>
              <p className="text-gray-300 text-xl font-semibold mb-2">Uptime</p>
              <p className="text-gray-400 text-sm">
                Reliable 24/7 monitoring and data collection
              </p>
            </div>

            <div className="theme-testimonial text-center">
              <div className="text-5xl font-bold theme-text-gradient mb-2">85%</div>
              <p className="text-gray-300 text-xl font-semibold mb-2">Fraud Reduction</p>
              <p className="text-gray-400 text-sm">
                Through AI-powered anomaly detection
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Benefits Section */}
      <section className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-4xl font-bold text-center mb-4">
            <span className="text-white">Key </span>
            <span className="theme-text-gradient">Benefits</span>
          </h2>
          <p className="text-center text-gray-400 mb-16">
            Transforming energy management for Électricité de Guinée
          </p>

          <div className="grid md:grid-cols-3 gap-6">
            <div className="theme-testimonial">
              <div className="text-5xl mb-4">⚡</div>
              <p className="text-gray-100 font-semibold mb-2 text-lg">Reduced Energy Losses</p>
              <p className="text-gray-300 text-sm">
                "The EDG-IA platform has helped us identify and reduce non-technical 
                losses by over 30% through advanced fraud detection and real-time monitoring."
              </p>
              <div className="flex items-center gap-3 mt-4">
                <div className="w-10 h-10 rounded-full bg-gradient-neon"></div>
                <div>
                  <p className="font-bold text-white">Operations Team</p>
                  <p className="text-sm text-gray-400">EDG Guinea</p>
                </div>
              </div>
            </div>

            <div className="theme-testimonial">
              <div className="text-5xl mb-4">🔧</div>
              <p className="text-gray-100 font-semibold mb-2 text-lg">Proactive Maintenance</p>
              <p className="text-gray-300 text-sm">
                "Predictive maintenance has transformed our operations. We can now 
                prevent equipment failures before they happen, saving time and resources."
              </p>
              <div className="flex items-center gap-3 mt-4">
                <div className="w-10 h-10 rounded-full bg-gradient-purple"></div>
                <div>
                  <p className="font-bold text-white">Maintenance Team</p>
                  <p className="text-sm text-gray-400">EDG Technical</p>
                </div>
              </div>
            </div>

            <div className="theme-testimonial">
              <div className="text-5xl mb-4">📊</div>
              <p className="text-gray-100 font-semibold mb-2 text-lg">Data-Driven Decisions</p>
              <p className="text-gray-300 text-sm">
                "The real-time analytics and comprehensive dashboards provide us with 
                actionable insights that help us make informed strategic decisions."
              </p>
              <div className="flex items-center gap-3 mt-4">
                <div className="w-10 h-10 rounded-full bg-gradient-cyan"></div>
                <div>
                  <p className="font-bold text-white">Management Team</p>
                  <p className="text-sm text-gray-400">EDG Leadership</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section id="contact" className="py-20 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-4xl md:text-5xl font-bold mb-6">
            <span className="theme-text-gradient">Ready to Transform</span>
            <br />
            <span className="text-white">Your Energy Management?</span>
          </h2>
          <p className="text-xl text-gray-300 mb-8">
            Join the future of smart metering with EDG-IA
          </p>
          <div className="flex gap-4 justify-center flex-wrap">
            <button 
              onClick={() => router.push('/login')}
              className="theme-btn-primary text-lg px-8 py-4"
            >
              Get Started Now
            </button>
            <button 
              onClick={() => router.push('/dashboard')}
              className="theme-btn-secondary text-lg px-8 py-4"
            >
              View Demo Dashboard
            </button>
          </div>

          <PublicFooter />
        </div>
      </section>
    </div>
  );
}
