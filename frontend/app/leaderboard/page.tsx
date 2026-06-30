"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

interface LeaderboardEntry {
    rank: number;
    index_number: string;
    cgpa: number;
    total_credits: number;
}

export default function LeaderboardPage() {
    const router = useRouter();
    const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
    const [loading, setLoading] = useState(true);
    const [batchYear, setBatchYear] = useState<number | undefined>();
    const [isLoggedIn, setIsLoggedIn] = useState(false);
    const [userRole, setUserRole] = useState<string | null>(null);

    useEffect(() => {
        // Check if user is logged in
        const token = localStorage.getItem("access_token");
        const role = localStorage.getItem("user_role");
        setIsLoggedIn(!!token);
        setUserRole(role);

        loadLeaderboard();
    }, [batchYear]);

    const loadLeaderboard = async () => {
        setLoading(true);
        try {
            const data = await api.getLeaderboard(batchYear);
            setLeaderboard(data.leaderboard);
        } catch (err) {
            console.error(err);
        } finally {
            setLoading(false);
        }
    };

    const handleLogout = () => {
        api.logout();
        setIsLoggedIn(false);
        setUserRole(null);
        router.push("/");
    };

    return (
        <div className="min-h-screen bg-gradient-to-br from-indigo-50 via-white to-purple-50">
            {/* Header */}
            <nav className="border-b bg-white/80 backdrop-blur-sm">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div className="flex justify-between items-center h-16">
                        <Link href="/" className="flex items-center space-x-2">
                            <div className="w-8 h-8 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-lg"></div>
                            <span className="text-2xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
                                GradeLens
                            </span>
                        </Link>
                        <div className="flex items-center space-x-4">
                            {isLoggedIn ? (
                                <>
                                    {userRole === "admin" && (
                                        <>
                                            <Link href="/admin/dashboard" className="text-gray-700 hover:text-indigo-600">
                                                Dashboard
                                            </Link>
                                            <Link href="/admin/modules" className="text-gray-700 hover:text-indigo-600">
                                                Modules
                                            </Link>
                                            <Link href="/admin/students" className="text-gray-700 hover:text-indigo-600">
                                                Students
                                            </Link>
                                        </>
                                    )}
                                    <button
                                        onClick={handleLogout}
                                        className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300"
                                    >
                                        Logout
                                    </button>
                                </>
                            ) : (
                                <Link
                                    href="/login"
                                    className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
                                >
                                    Login
                                </Link>
                            )}
                        </div>
                    </div>
                </div>
            </nav>

            {/* Main Content */}
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
                <div className="text-center mb-8">
                    <h1 className="text-4xl font-bold text-gray-900 mb-2">Student Leaderboard</h1>
                    <p className="text-gray-600">Top performers ranked by CGPA</p>
                </div>

                {/* Filters */}
                <div className="bg-white rounded-xl shadow-sm p-6 mb-8">
                    <div className="flex items-center space-x-4">
                        <label className="text-sm font-medium text-gray-700">Filter by Batch:</label>
                        <select
                            value={batchYear || ""}
                            onChange={(e) => setBatchYear(e.target.value ? parseInt(e.target.value) : undefined)}
                            className="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                        >
                            <option value="">All Batches</option>
                            <option value="2022">2022</option>
                            <option value="2023">2023</option>
                            <option value="2024">2024</option>
                        </select>
                    </div>
                </div>

                {/* Leaderboard Table */}
                <div className="bg-white rounded-xl shadow-lg overflow-hidden">
                    {loading ? (
                        <div className="p-12 text-center text-gray-500">Loading...</div>
                    ) : leaderboard.length === 0 ? (
                        <div className="p-12 text-center text-gray-500">No students found</div>
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="w-full">
                                <thead className="bg-gradient-to-r from-indigo-600 to-purple-600 text-white">
                                    <tr>
                                        <th className="px-6 py-4 text-left text-sm font-semibold">Rank</th>
                                        <th className="px-6 py-4 text-left text-sm font-semibold">Index Number</th>
                                        <th className="px-6 py-4 text-left text-sm font-semibold">CGPA</th>
                                        <th className="px-6 py-4 text-left text-sm font-semibold">Credits</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-200">
                                    {leaderboard.map((entry, index) => (
                                        <tr
                                            key={entry.index_number}
                                            className={`hover:bg-gray-50 ${index < 3 ? "bg-yellow-50" : ""
                                                }`}
                                        >
                                            <td className="px-6 py-4">
                                                <div className="flex items-center">
                                                    {index === 0 && <span className="text-2xl mr-2">🥇</span>}
                                                    {index === 1 && <span className="text-2xl mr-2">🥈</span>}
                                                    {index === 2 && <span className="text-2xl mr-2">🥉</span>}
                                                    <span className="font-semibold text-gray-900">
                                                        {entry.rank}
                                                    </span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 font-mono text-gray-900">
                                                {entry.index_number}
                                            </td>
                                            <td className="px-6 py-4">
                                                <span className="font-bold text-indigo-600 text-lg">
                                                    {entry.cgpa.toFixed(2)}
                                                </span>
                                            </td>
                                            <td className="px-6 py-4 text-gray-600">
                                                {entry.total_credits.toFixed(1)}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </div>

                {/* Stats */}
                {leaderboard.length > 0 && (
                    <div className="mt-8 grid md:grid-cols-3 gap-6">
                        <div className="bg-white rounded-xl shadow-sm p-6 text-center">
                            <div className="text-3xl font-bold text-indigo-600">
                                {leaderboard.length}
                            </div>
                            <div className="text-gray-600 mt-1">Total Students</div>
                        </div>
                        <div className="bg-white rounded-xl shadow-sm p-6 text-center">
                            <div className="text-3xl font-bold text-purple-600">
                                {leaderboard[0]?.cgpa.toFixed(2)}
                            </div>
                            <div className="text-gray-600 mt-1">Highest CGPA</div>
                        </div>
                        <div className="bg-white rounded-xl shadow-sm p-6 text-center">
                            <div className="text-3xl font-bold text-pink-600">
                                {(leaderboard.reduce((sum, e) => sum + e.cgpa, 0) / leaderboard.length).toFixed(2)}
                            </div>
                            <div className="text-gray-600 mt-1">Average CGPA</div>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}
