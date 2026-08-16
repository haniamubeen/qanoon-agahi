import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Users, UserCheck, UserX, Activity, Search, ChevronDown, ChevronUp, BarChart3, Eye, Trash2, MoreHorizontal, TrendingUp, Globe, Calendar, Power } from 'lucide-react';
import { apiAdminStats, apiAdminUsers, apiAdminToggleUser, apiAdminDeleteUser } from '../api';
import { useAuth } from '../context/AuthContext';

/* ───── Bar Chart Component (Canvas) ───── */
function BarChart({ data, width = 400, height = 220 }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !data || data.length === 0) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);
    canvas.style.width = width + 'px';
    canvas.style.height = height + 'px';

    const isDark = document.documentElement.classList.contains('dark');
    const textColor = isDark ? '#8b949e' : '#3d6e45';
    const barColor = isDark ? '#22c55e' : '#16a34a';

    const padding = { top: 20, right: 20, bottom: 40, left: 40 };
    const chartW = width - padding.left - padding.right;
    const chartH = height - padding.top - padding.bottom;
    const maxVal = Math.max(...data.map(d => d.count)) * 1.2 || 1;
    const barWidth = chartW / data.length * 0.6;
    const gap = chartW / data.length * 0.4;

    ctx.clearRect(0, 0, width, height);

    // Grid lines
    ctx.strokeStyle = isDark ? 'rgba(48,54,61,0.5)' : 'rgba(205,227,209,0.8)';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = padding.top + (chartH / 4) * i;
      ctx.beginPath();
      ctx.moveTo(padding.left, y);
      ctx.lineTo(width - padding.right, y);
      ctx.stroke();
      ctx.fillStyle = textColor;
      ctx.font = '11px Inter, sans-serif';
      ctx.textAlign = 'right';
      ctx.fillText(Math.round(maxVal - (maxVal / 4) * i), padding.left - 8, y + 4);
    }

    // Bars with rounded tops
    data.forEach((d, i) => {
      const x = padding.left + (chartW / data.length) * i + gap / 2;
      const barH = (d.count / maxVal) * chartH;
      const y = padding.top + chartH - barH;
      const radius = 6;

      // Gradient fill
      const grad = ctx.createLinearGradient(x, y, x, padding.top + chartH);
      grad.addColorStop(0, barColor);
      grad.addColorStop(1, isDark ? 'rgba(34,197,94,0.3)' : 'rgba(22,163,74,0.4)');
      ctx.fillStyle = grad;

      ctx.beginPath();
      ctx.moveTo(x, padding.top + chartH);
      ctx.lineTo(x, y + radius);
      ctx.quadraticCurveTo(x, y, x + radius, y);
      ctx.lineTo(x + barWidth - radius, y);
      ctx.quadraticCurveTo(x + barWidth, y, x + barWidth, y + radius);
      ctx.lineTo(x + barWidth, padding.top + chartH);
      ctx.closePath();
      ctx.fill();

      // Value on top
      ctx.fillStyle = textColor;
      ctx.font = 'bold 12px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(d.count, x + barWidth / 2, y - 6);

      // Month label
      ctx.fillStyle = textColor;
      ctx.font = '12px Inter, sans-serif';
      ctx.fillText(d.month, x + barWidth / 2, height - 12);
    });
  }, [data, width, height]);

  if (!data || data.length === 0) {
    return <div className="w-full flex items-center justify-center text-brand-500 dark:text-slate-400 font-medium" style={{ height: height + 'px' }}>Not enough data for chart.</div>;
  }

  return <canvas ref={canvasRef} className="w-full max-w-full" />;
}

/* ───── Doughnut Chart Component (Canvas) ───── */
function DoughnutChart({ data, width = 220, height = 220 }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !data || data.length === 0) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);
    canvas.style.width = width + 'px';
    canvas.style.height = height + 'px';

    const isDark = document.documentElement.classList.contains('dark');
    const total = data.reduce((s, d) => s + d.count, 0);
    const cx = width / 2;
    const cy = height / 2;
    const outerR = Math.min(cx, cy) - 10;
    const innerR = outerR * 0.6;

    ctx.clearRect(0, 0, width, height);

    let startAngle = -Math.PI / 2;
    data.forEach((d) => {
      const sliceAngle = (d.count / total) * 2 * Math.PI;
      ctx.beginPath();
      ctx.arc(cx, cy, outerR, startAngle, startAngle + sliceAngle);
      ctx.arc(cx, cy, innerR, startAngle + sliceAngle, startAngle, true);
      ctx.closePath();
      ctx.fillStyle = d.color;
      ctx.fill();
      startAngle += sliceAngle;
    });

    // Center text
    ctx.fillStyle = isDark ? '#e2e8f0' : '#0f2215';
    ctx.font = 'bold 24px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(total, cx, cy - 8);
    ctx.fillStyle = isDark ? '#8b949e' : '#5a9464';
    ctx.font = '11px Inter, sans-serif';
    ctx.fillText('Total Users', cx, cy + 14);
  }, [data, width, height]);

  if (!data || data.length === 0) {
    return <div className="w-full flex items-center justify-center text-brand-500 dark:text-slate-400 font-medium" style={{ height: height + 'px', width: width + 'px' }}>No Data.</div>;
  }

  return <canvas ref={canvasRef} />;
}

/* ───── Stat Card ───── */
function StatCard({ icon: Icon, label, value, trend, trendUp, color }) {
  return (
    <div className="bg-brand-50 dark:bg-dark-surface border border-brand-100 dark:border-dark-border rounded-2xl p-5 flex items-center gap-4 shadow-sm hover:shadow-md transition-all">
      <div className={`w-12 h-12 rounded-xl flex items-center justify-center ${color}`}>
        <Icon size={22} className="text-white" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-brand-500 dark:text-slate-400 font-medium">{label}</p>
        <p className="text-2xl font-extrabold text-brand-900 dark:text-white">{value}</p>
      </div>
      {trend && (
        <div className={`flex items-center gap-1 text-xs font-semibold px-2 py-1 rounded-full ${trendUp ? 'bg-accent-100 dark:bg-accent-900/30 text-accent-700 dark:text-accent-400' : 'bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400'}`}>
          <TrendingUp size={12} className={!trendUp ? 'rotate-180' : ''} />
          {trend}
        </div>
      )}
    </div>
  );
}

/* ───── Status Badge ───── */
function StatusBadge({ status }) {
  const styles = {
    active: 'bg-accent-100 dark:bg-accent-900/30 text-accent-700 dark:text-accent-400',
    inactive: 'bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400',
    pending: 'bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400',
  };
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${styles[status] || styles.active}`}>
      {status}
    </span>
  );
}

/* ───── Main Dashboard ───── */
export default function AdminDashboard() {
  const { user } = useAuth();
  
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [totalUsers, setTotalUsers] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [currentPage, setCurrentPage] = useState(1);
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortField, setSortField] = useState('created_at');
  const [sortDir, setSortDir] = useState('desc');
  const [selectedUsers, setSelectedUsers] = useState([]);

  // Debounce search
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchQuery);
      setCurrentPage(1); // reset page on search
    }, 300);
    return () => clearTimeout(handler);
  }, [searchQuery]);

  const fetchStats = async () => {
    try {
      const statsData = await apiAdminStats();
      setStats(statsData);
    } catch (err) {
      console.error(err);
    }
  };

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const usersData = await apiAdminUsers({
        search: debouncedSearch,
        status: statusFilter,
        page: currentPage,
        per_page: 20,
        sort_by: sortField,
        sort_dir: sortDir
      });
      setUsers(usersData.users || []);
      setTotalUsers(usersData.total || 0);
      setTotalPages(usersData.total_pages || 1);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to load users');
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, currentPage, sortField, sortDir]);

  useEffect(() => {
    fetchStats();
  }, []);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const toggleSort = (field) => {
    if (sortField === field) {
      setSortDir(prev => prev === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDir('desc');
    }
  };

  const SortIcon = ({ field }) => (
    sortField === field
      ? (sortDir === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)
      : <ChevronDown size={14} className="opacity-30" />
  );

  const toggleSelectAll = () => {
    if (selectedUsers.length === users.length && users.length > 0) {
      setSelectedUsers([]);
    } else {
      setSelectedUsers(users.map(u => u.id));
    }
  };

  const toggleSelect = (id) => {
    setSelectedUsers(prev =>
      prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]
    );
  };

  const handleToggleStatus = async (userId, isActive) => {
    try {
      await apiAdminToggleUser(userId, !isActive);
      fetchUsers();
      fetchStats();
    } catch (err) {
      alert(err.message || 'Failed to toggle user status');
    }
  };

  const handleDeleteUser = async (userId) => {
    if (window.confirm("Are you sure you want to delete this user?")) {
      try {
        await apiAdminDeleteUser(userId);
        fetchUsers();
        fetchStats();
      } catch (err) {
        alert(err.message || 'Failed to delete user');
      }
    }
  };

  const monthlySignups = stats?.monthly_signups || [];
  const cityDistribution = stats?.city_distribution || [];

  return (
    <div className="pt-16 bg-brand-50 dark:bg-dark-bg min-h-screen">

      {/* Header */}
      <div className="bg-brand-100 dark:bg-dark-surface border-b border-brand-200 dark:border-dark-border px-6 py-8">
        <div className="max-w-7xl mx-auto">
          <h1 className="text-3xl font-extrabold text-brand-900 dark:text-white">
            Welcome, {user?.full_name || 'Admin'}
          </h1>
          <p className="text-brand-500 dark:text-slate-400 mt-1">Manage users, view analytics, and monitor platform activity.</p>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-8">

        {/* ── Stat Cards ── */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard icon={Users} label="Total Users" value={stats?.total_users || 0} color="bg-accent-600" />
          <StatCard icon={UserCheck} label="Active Users" value={stats?.active_users || 0} color="bg-emerald-500" />
          <StatCard icon={UserX} label="Inactive" value={stats?.inactive_users || 0} color="bg-red-500" />
          <StatCard icon={Activity} label="Total Queries" value={stats?.total_queries || 0} color="bg-amber-500" />
        </div>

        {/* ── Charts Row ── */}
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">

          {/* Bar Chart */}
          <div className="lg:col-span-3 bg-brand-50 dark:bg-dark-surface border border-brand-100 dark:border-dark-border rounded-2xl p-6 shadow-sm flex flex-col">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h3 className="font-bold text-brand-900 dark:text-white flex items-center gap-2">
                  <BarChart3 size={18} className="text-accent-600" /> Monthly Signups
                </h3>
                <p className="text-xs text-brand-400 dark:text-dark-muted mt-1">New user registrations per month</p>
              </div>
            </div>
            <div className="flex-1 flex items-center justify-center">
              <BarChart data={monthlySignups} width={500} height={220} />
            </div>
          </div>

          {/* Doughnut Chart */}
          <div className="lg:col-span-2 bg-brand-50 dark:bg-dark-surface border border-brand-100 dark:border-dark-border rounded-2xl p-6 shadow-sm flex flex-col">
            <h3 className="font-bold text-brand-900 dark:text-white flex items-center gap-2 mb-6">
              <Globe size={18} className="text-accent-600" /> Users by City
            </h3>
            <div className="flex flex-col items-center justify-center gap-4 flex-1">
              <DoughnutChart data={cityDistribution} width={180} height={180} />
              {cityDistribution.length > 0 && (
                <div className="grid grid-cols-2 gap-x-6 gap-y-2 mt-2 w-full">
                  {cityDistribution.map((d) => (
                    <div key={d.city} className="flex items-center gap-2 text-sm">
                      <div className="w-3 h-3 rounded-full flex-shrink-0" style={{ backgroundColor: d.color }} />
                      <span className="text-brand-600 dark:text-slate-400">{d.city}</span>
                      <span className="ml-auto font-semibold text-brand-800 dark:text-slate-200">{d.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* ── User Table ── */}
        <div className="bg-brand-50 dark:bg-dark-surface border border-brand-100 dark:border-dark-border rounded-2xl shadow-sm overflow-hidden">

          {/* Table Header */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-5 border-b border-brand-100 dark:border-dark-border">
            <h3 className="font-bold text-brand-900 dark:text-white text-lg flex items-center gap-2">
              <Users size={20} className="text-accent-600" /> All Users
              <span className="text-sm font-normal text-brand-400 dark:text-dark-muted ml-1">({totalUsers})</span>
            </h3>
            <div className="flex items-center gap-3 w-full sm:w-auto">
              {/* Search */}
              <div className="relative flex-1 sm:flex-initial">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-brand-400" />
                <input
                  type="text"
                  placeholder="Search users..."
                  value={searchQuery}
                  onChange={e => setSearchQuery(e.target.value)}
                  className="w-full sm:w-56 pl-9 pr-3 py-2 text-sm bg-brand-50 dark:bg-dark-bg border border-brand-200 dark:border-dark-border rounded-xl focus:outline-none focus:ring-1 focus:ring-accent-500 text-brand-700 dark:text-slate-300"
                />
              </div>
              {/* Status filter */}
              <select
                value={statusFilter}
                onChange={e => {
                  setStatusFilter(e.target.value);
                  setCurrentPage(1);
                }}
                className="px-3 py-2 text-sm bg-brand-50 dark:bg-dark-bg border border-brand-200 dark:border-dark-border rounded-xl focus:outline-none focus:ring-1 focus:ring-accent-500 text-brand-700 dark:text-slate-300"
              >
                <option value="all">All Status</option>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>

          {/* Table */}
          <div className="overflow-x-auto relative">
            {loading && (
              <div className="absolute inset-0 bg-brand-50/50 dark:bg-dark-bg/50 flex items-center justify-center z-10 min-h-[200px]">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-600"></div>
              </div>
            )}
            
            {error && !loading && (
              <div className="p-4 text-center text-red-500 min-h-[200px] flex items-center justify-center">
                {error}
              </div>
            )}

            {!error && (
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-brand-100/50 dark:bg-dark-bg/50 text-left">
                    <th className="py-3 px-5 w-10">
                      <input
                        type="checkbox"
                        checked={selectedUsers.length === users.length && users.length > 0}
                        onChange={toggleSelectAll}
                        className="rounded text-accent-600 focus:ring-accent-500"
                      />
                    </th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400 cursor-pointer select-none" onClick={() => toggleSort('full_name')}>
                      <div className="flex items-center gap-1">Name <SortIcon field="full_name" /></div>
                    </th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400 cursor-pointer select-none" onClick={() => toggleSort('email')}>
                      <div className="flex items-center gap-1">Email <SortIcon field="email" /></div>
                    </th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400">Status</th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400 cursor-pointer select-none" onClick={() => toggleSort('query_count')}>
                      <div className="flex items-center gap-1">Queries <SortIcon field="query_count" /></div>
                    </th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400 cursor-pointer select-none" onClick={() => toggleSort('created_at')}>
                      <div className="flex items-center gap-1">Joined <SortIcon field="created_at" /></div>
                    </th>
                    <th className="py-3 px-3 font-semibold text-brand-600 dark:text-slate-400">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-100 dark:divide-dark-border">
                  {users.length === 0 && !loading && (
                    <tr>
                      <td colSpan="7" className="py-8 text-center text-brand-500 dark:text-slate-400">
                        No users found.
                      </td>
                    </tr>
                  )}
                  {users.map((u) => (
                    <tr
                      key={u.id}
                      className={`hover:bg-brand-100/40 dark:hover:bg-dark-card/50 transition-colors ${selectedUsers.includes(u.id) ? 'bg-accent-50/50 dark:bg-accent-900/10' : ''}`}
                    >
                      <td className="py-3 px-5">
                        <input
                          type="checkbox"
                          checked={selectedUsers.includes(u.id)}
                          onChange={() => toggleSelect(u.id)}
                          className="rounded text-accent-600 focus:ring-accent-500"
                        />
                      </td>
                      <td className="py-3 px-3">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-accent-100 dark:bg-accent-900/30 flex items-center justify-center text-sm font-bold text-accent-700 dark:text-accent-400">
                            {u.full_name ? u.full_name.charAt(0).toUpperCase() : '?'}
                          </div>
                          <span className="font-medium text-brand-800 dark:text-slate-200">{u.full_name || 'N/A'}</span>
                        </div>
                      </td>
                      <td className="py-3 px-3 text-brand-500 dark:text-slate-400">{u.email}</td>
                      <td className="py-3 px-3"><StatusBadge status={u.is_active ? 'active' : 'inactive'} /></td>
                      <td className="py-3 px-3 font-semibold text-brand-800 dark:text-slate-200">{u.query_count || 0}</td>
                      <td className="py-3 px-3 text-brand-500 dark:text-slate-400">
                        <div className="flex items-center gap-1">
                          <Calendar size={12} className="flex-shrink-0" />
                          {new Date(u.created_at).toLocaleDateString('en-PK', { day: 'numeric', month: 'short', year: 'numeric' })}
                        </div>
                      </td>
                      <td className="py-3 px-3">
                        <div className="flex items-center gap-1">
                          <button 
                            onClick={() => handleToggleStatus(u.id, u.is_active)}
                            className="p-1.5 rounded-lg hover:bg-brand-100 dark:hover:bg-dark-card text-brand-400 hover:text-accent-600 transition-colors" 
                            title={u.is_active ? "Deactivate User" : "Activate User"}
                          >
                            <Power size={16} />
                          </button>
                          <button 
                            onClick={() => handleDeleteUser(u.id)}
                            className="p-1.5 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20 text-brand-400 hover:text-red-500 transition-colors" 
                            title="Delete"
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* Table Footer */}
          <div className="flex items-center justify-between p-4 border-t border-brand-100 dark:border-dark-border text-sm text-brand-500 dark:text-slate-400">
            <span>Showing {users.length} of {totalUsers} users</span>
            <div className="flex items-center gap-4">
              {selectedUsers.length > 0 && (
                <span className="text-accent-600 dark:text-accent-400 font-semibold">{selectedUsers.length} selected</span>
              )}
              {totalPages > 1 && (
                <div className="flex gap-2">
                  <button 
                    disabled={currentPage === 1}
                    onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                    className="px-2 py-1 bg-brand-100 dark:bg-dark-surface rounded disabled:opacity-50 text-brand-700 dark:text-slate-300"
                  >
                    Prev
                  </button>
                  <span className="px-2 py-1">Page {currentPage} of {totalPages}</span>
                  <button 
                    disabled={currentPage === totalPages}
                    onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                    className="px-2 py-1 bg-brand-100 dark:bg-dark-surface rounded disabled:opacity-50 text-brand-700 dark:text-slate-300"
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
