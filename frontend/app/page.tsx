/**
 * Home/Landing page
 */

import Link from "next/link";
import { ArrowRight, BarChart3, Briefcase, Users, Zap } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900">
      <nav className="flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-blue-600 flex items-center justify-center">
            <span className="text-white font-bold text-sm">JAP</span>
          </div>
          <h1 className="text-xl font-bold text-white">Job Apply Portal</h1>
        </div>
        <div className="flex items-center gap-4">
          <Link href="/login">
            <Button variant="ghost" className="text-white">
              Login
            </Button>
          </Link>
          <Link href="/register">
            <Button className="bg-blue-600 hover:bg-blue-700">Sign Up</Button>
          </Link>
        </div>
      </nav>

      <section className="max-w-6xl mx-auto px-6 py-20 text-center space-y-6">
        <h2 className="text-5xl md:text-6xl font-bold text-white">Automate Your Job Search</h2>
        <p className="text-xl text-slate-400 max-w-2xl mx-auto">
          An AI-powered job search assistant that finds relevant opportunities, applies automatically,
          and tracks your progress.
        </p>
        <div className="flex items-center justify-center gap-4">
          <Link href="/register">
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700">
              Get Started
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
          </Link>
          <Link href="/login">
            <Button size="lg" variant="outline" className="border-slate-600 text-white hover:bg-slate-800">
              Login
            </Button>
          </Link>
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-6 py-16">
        <h3 className="text-3xl font-bold text-white mb-12 text-center">Powerful Features</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[
            {
              icon: <Zap className="w-8 h-8 text-blue-400" />,
              title: "Smart Matching",
              description: "AI-powered job matching based on your resume",
            },
            {
              icon: <Briefcase className="w-8 h-8 text-blue-400" />,
              title: "Auto-Apply",
              description: "Automatically apply to matching positions",
            },
            {
              icon: <BarChart3 className="w-8 h-8 text-blue-400" />,
              title: "Analytics",
              description: "Track your application metrics and conversions",
            },
            {
              icon: <Users className="w-8 h-8 text-blue-400" />,
              title: "Referrals",
              description: "Manage your referral contacts and network",
            },
          ].map((feature) => (
            <div
              key={feature.title}
              className="bg-slate-800 border border-slate-700 rounded-lg p-6 hover:border-blue-600 transition-colors"
            >
              <div className="mb-4">{feature.icon}</div>
              <h4 className="text-lg font-semibold text-white mb-2">{feature.title}</h4>
              <p className="text-slate-400">{feature.description}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-gradient-to-r from-blue-600 to-blue-700 py-12">
        <div className="max-w-4xl mx-auto px-6 text-center space-y-6">
          <h3 className="text-3xl font-bold text-white">Ready to accelerate your job search?</h3>
          <p className="text-blue-100">Join hundreds of professionals automating their job search with AI.</p>
          <Link href="/register">
            <Button size="lg" className="bg-white text-blue-600 hover:bg-slate-100">
              Start for Free
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
          </Link>
        </div>
      </section>

      <footer className="border-t border-slate-700 py-8 px-6 text-center text-slate-400">
        <p>&copy; 2026 Job Apply Portal. All rights reserved.</p>
      </footer>
    </div>
  );
}
