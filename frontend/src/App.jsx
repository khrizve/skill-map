import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  Youtube,
  FileText,
  CheckCircle2,
  Circle,
  Clock,
  Send,
  Plus,
  Trash2,
  LogOut,
  ChevronDown,
  ChevronRight,
  Play,
  ExternalLink,
  Code2,
  MessageSquare,
  ThumbsUp,
  Eye,
  Compass,
  User as UserIcon,
  Lock,
  Mail,
  Loader2,
  ArrowLeft,
  Check,
  Cpu,
  Sun,
  Moon,
  GitBranch,
  LayoutGrid,
  Flame,
  Trophy,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  BookOpen,
} from 'lucide-react';
import {
  api,
  getStoredToken,
  setStoredToken,
  getStoredModel,
  setStoredModel,
} from './api';
import MarkdownText from './MarkdownText';

const FALLBACK_MODELS = [
  {
    id: 'gemini-2.5-flash',
    label: 'Gemini 2.5 Flash',
    badge: 'Balanced',
    description: 'Fast reasoning & structured curriculum generation',
  },
  {
    id: 'gemini-2.5-pro',
    label: 'Gemini 2.5 Pro',
    badge: 'Pro',
    description: 'Deep reasoning for complex topics & coding labs',
  },
  {
    id: 'gemini-2.5-flash-lite',
    label: 'Gemini 2.5 Flash-Lite',
    badge: 'Ultra Fast',
    description: 'Lowest latency & lightweight tutor responses',
  },
  {
    id: 'gemini-2.0-flash',
    label: 'Gemini 2.0 Flash',
    badge: 'Stable',
    description: 'Reliable general-purpose course & chat model',
  },
  {
    id: 'gemini-2.0-flash-lite',
    label: 'Gemini 2.0 Flash-Lite',
    badge: 'Lite',
    description: 'High-speed quota-friendly responses',
  },
];

const POPULAR_SKILLS = [
  { name: 'Python', badge: 'AI & Backend' },
  { name: 'C++', badge: 'Systems' },
  { name: 'React', badge: 'Frontend' },
  { name: 'JavaScript', badge: 'Web' },
  { name: 'Rust', badge: 'Systems' },
  { name: 'DSA', badge: 'Interviews' },
  { name: 'Machine Learning', badge: 'AI' },
  { name: 'System Design', badge: 'Architecture' },
];

const LEVELS = [
  { id: 'Beginner', label: 'Beginner', desc: 'Core fundamentals & syntax' },
  { id: 'Intermediate', label: 'Intermediate', desc: 'Patterns & real projects' },
  { id: 'Advanced', label: 'Advanced', desc: 'Internals & optimization' },
];

const LANGUAGES = [
  { id: 'English', label: 'English', badge: 'EN', desc: 'English videos & official docs' },
  { id: 'Bangla', label: 'বাংলা (Bangla)', badge: 'বাংলা', desc: 'বাংলা ইউটিউব ভিডিও ও ডকুমেন্টেশন' },
];

const DAY_PRESETS = [3, 7, 14, 21, 30];

export default function App() {
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem('skillmap_theme');
    return saved === 'paper' ? 'paper' : 'terra';
  });
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authMode, setAuthMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '' });
  const [authError, setAuthError] = useState('');
  const [authSubmitting, setAuthSubmitting] = useState(false);

  // App state
  const [modules, setModules] = useState([]);
  const [activeModule, setActiveModule] = useState(null);
  const [activeDay, setActiveDay] = useState(1);
  const [view, setView] = useState('dashboard'); // 'dashboard' | 'generator' | 'course'
  const [courseMode, setCourseMode] = useState('lesson'); // 'lesson' | 'map'
  const [lessonTab, setLessonTab] = useState('resources'); // 'resources' | 'guide' | 'lab'
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [tutorOpen, setTutorOpen] = useState(true);
  const [embeddedVideoId, setEmbeddedVideoId] = useState(null);

  // Course Generator Wizard state
  const [genForm, setGenForm] = useState({
    skill: 'Python',
    level: 'Beginner',
    language: 'English',
    days: 7,
    daily_hours: '2 hours',
    goal: '',
  });
  const [generating, setGenerating] = useState(false);
  const [genStage, setGenStage] = useState('');
  const [genError, setGenError] = useState('');

  // AI Tutor Chat state
  const [chatInput, setChatInput] = useState('');
  const [chatSending, setChatSending] = useState(false);
  const chatEndRef = useRef(null);

  // Day Notes state
  const [noteDraft, setNoteDraft] = useState('');
  const [noteSaved, setNoteSaved] = useState(false);

  // AI Model Switcher state (API key is loaded strictly from backend .env)
  const [aiModels, setAiModels] = useState(FALLBACK_MODELS);
  const [selectedModel, setSelectedModel] = useState(() => getStoredModel() || 'gemini-2.5-flash');
  const [showModelMenu, setShowModelMenu] = useState(false);
  const [backendHasKey, setBackendHasKey] = useState(false);
  const modelMenuRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('skillmap_theme', theme);
  }, [theme]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (modelMenuRef.current && !modelMenuRef.current.contains(e.target)) {
        setShowModelMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    // Clean up any legacy browser-stored API key
    localStorage.removeItem('skillmap_gemini_key');

    api.getModels()
      .then((res) => {
        if (Array.isArray(res.models) && res.models.length > 0) {
          setAiModels(res.models);
        }
        setBackendHasKey(Boolean(res.env_key_configured));

        const stored = getStoredModel();
        const resolvedModel = stored || res.active_model || 'gemini-2.5-flash';
        setSelectedModel(resolvedModel);
        setStoredModel(resolvedModel);
        if (stored && stored !== res.active_model) {
          api.selectModel(stored).catch(() => {});
        }
      })
      .catch(() => {
        api.health()
          .then((res) => {
            setBackendHasKey(Boolean(res.gemini_env_configured));
            if (res.active_model && !getStoredModel()) {
              setSelectedModel(res.active_model);
              setStoredModel(res.active_model);
            }
          })
          .catch(() => {});
      });

    const token = getStoredToken();
    if (!token) {
      setAuthLoading(false);
      return;
    }
    api.me()
      .then((u) => {
        setUser(u);
        return api.listModules();
      })
      .then((mods) => {
        setModules(mods || []);
        if (!mods || mods.length === 0) {
          setView('generator');
        }
      })
      .catch(() => {
        setStoredToken('');
        setUser(null);
      })
      .finally(() => setAuthLoading(false));
  }, []);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [activeModule?.chat_history, chatSending]);

  useEffect(() => {
    if (activeModule) {
      const notes = activeModule.progress?.day_notes || {};
      setNoteDraft(notes[String(activeDay)] || '');
      setEmbeddedVideoId(null);
    }
  }, [activeModule?.id, activeDay]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthSubmitting(true);
    try {
      const res =
        authMode === 'register'
          ? await api.register(authForm)
          : await api.login({ email: authForm.email, password: authForm.password });
      setStoredToken(res.access_token);
      setUser(res.user);
      const mods = await api.listModules();
      setModules(mods || []);
      setView(mods && mods.length > 0 ? 'dashboard' : 'generator');
    } catch (err) {
      setAuthError(err.message || 'Authentication failed');
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleQuickDemoLogin = async () => {
    setAuthError('');
    setAuthSubmitting(true);
    const demoEmail = 'learner@skillmap.ai';
    const demoPassword = 'demo-password-123';
    try {
      let res;
      try {
        res = await api.login({ email: demoEmail, password: demoPassword });
      } catch {
        res = await api.register({
          name: 'Alex Rivera',
          email: demoEmail,
          password: demoPassword,
        });
      }
      setStoredToken(res.access_token);
      setUser(res.user);
      const mods = await api.listModules();
      setModules(mods || []);
      setView(mods && mods.length > 0 ? 'dashboard' : 'generator');
    } catch (err) {
      setAuthError(err.message || 'Could not initialize demo account');
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleLogout = () => {
    setStoredToken('');
    setUser(null);
    setModules([]);
    setActiveModule(null);
  };

  const handleGenerateModule = async (e) => {
    e.preventDefault();
    if (!genForm.skill.trim()) return;
    setGenError('');
    setGenerating(true);

    const stages = [
      `Stage 1: Architecting ${genForm.days}-day topic-wise roadmap for ${genForm.skill}...`,
      `Stage 2: Finding & verifying YouTube video availability per topic...`,
      `Stage 3: Discovering exact topic documentation & website URLs...`,
      `Stage 4: Preparing AI topic study guides & code examples...`,
    ];
    let stageIdx = 0;
    setGenStage(stages[0]);
    const interval = setInterval(() => {
      stageIdx = (stageIdx + 1) % stages.length;
      setGenStage(stages[stageIdx]);
    }, 1800);

    try {
      const created = await api.generateModule({
        ...genForm,
        days: Number(genForm.days) || 7,
        model: selectedModel,
      });
      const updatedList = await api.listModules();
      setModules(updatedList);
      setActiveModule(created);
      setActiveDay(1);
      setCourseMode('lesson');
      setView('course');
    } catch (err) {
      setGenError(err.message || 'Failed to generate module');
    } finally {
      clearInterval(interval);
      setGenerating(false);
    }
  };

  const openModule = async (modId) => {
    try {
      const fullMod = await api.getModule(modId);
      setActiveModule(fullMod);
      setActiveDay(fullMod.progress?.last_active_day || 1);
      setCourseMode('lesson');
      setView('course');
    } catch (err) {
      alert(err.message);
    }
  };

  const handleDeleteModule = async (e, modId) => {
    e.stopPropagation();
    try {
      await api.deleteModule(modId);
      setModules((prev) => prev.filter((m) => m.id !== modId));
      if (activeModule?.id === modId) {
        setActiveModule(null);
        setView('dashboard');
      }
    } catch (err) {
      alert(err.message);
    }
  };

  const toggleDayCompleted = async (dayNum) => {
    if (!activeModule) return;
    const currentCompleted = activeModule.progress?.completed_days || [];
    const exists = currentCompleted.includes(dayNum);
    const nextCompleted = exists
      ? currentCompleted.filter((d) => d !== dayNum)
      : [...currentCompleted, dayNum];

    const updated = await api.updateProgress(activeModule.id, {
      completed_days: nextCompleted,
      last_active_day: dayNum,
    });
    setActiveModule(updated);
    setModules((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
  };

  const toggleResourceCompleted = async (resId) => {
    if (!activeModule) return;
    const currentRes = activeModule.progress?.completed_resources || [];
    const exists = currentRes.includes(resId);
    const nextRes = exists ? currentRes.filter((r) => r !== resId) : [...currentRes, resId];

    const updated = await api.updateProgress(activeModule.id, {
      completed_resources: nextRes,
      last_active_day: activeDay,
    });
    setActiveModule(updated);
  };

  const saveDayNote = async () => {
    if (!activeModule) return;
    const updated = await api.updateProgress(activeModule.id, {
      day_notes: { [String(activeDay)]: noteDraft },
      last_active_day: activeDay,
    });
    setActiveModule(updated);
    setNoteSaved(true);
    setTimeout(() => setNoteSaved(false), 2000);
  };

  const handleSendChat = async (customText) => {
    const textToSend = (typeof customText === 'string' ? customText : chatInput).trim();
    if (!textToSend || !activeModule || chatSending) return;
    if (typeof customText !== 'string') setChatInput('');
    setTutorOpen(true);
    setChatSending(true);
    try {
      const res = await api.chatTutor(activeModule.id, {
        message: textToSend,
        active_day: activeDay,
        model: selectedModel,
      });
      setActiveModule((prev) => ({
        ...prev,
        chat_history: res.chat_history,
      }));
    } catch (err) {
      alert(err.message);
    } finally {
      setChatSending(false);
    }
  };

  const handleSelectModel = async (modelId) => {
    setSelectedModel(modelId);
    setStoredModel(modelId);
    setShowModelMenu(false);
    try {
      const res = await api.selectModel(modelId);
      if (Array.isArray(res.models) && res.models.length > 0) {
        setAiModels(res.models);
      }
      if (typeof res.env_key_configured === 'boolean') {
        setBackendHasKey(res.env_key_configured);
      }
    } catch {
      // Keep local selection active even if backend sync fails transiently
    }
  };

  const ThemePicker = () => {
    const isLight = theme === 'paper';
    return (
      <button
        type="button"
        onClick={() => setTheme(isLight ? 'terra' : 'paper')}
        title={isLight ? 'Switch to Terra Studio (Dark)' : 'Switch to Swiss Paper (Light)'}
        className="px-3 py-1.5 rounded-xl border text-xs font-semibold transition flex items-center gap-1.5 cursor-pointer"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-subtle)',
          color: 'var(--text-primary)',
        }}
      >
        {isLight ? (
          <>
            <Moon className="w-3.5 h-3.5" style={{ color: 'var(--accent-primary)' }} />
            <span className="hidden sm:inline">Terra Dark</span>
          </>
        ) : (
          <>
            <Sun className="w-3.5 h-3.5" style={{ color: 'var(--accent-secondary)' }} />
            <span className="hidden sm:inline">Paper Light</span>
          </>
        )}
      </button>
    );
  };

  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-base)' }}>
        <div className="flex items-center gap-3" style={{ color: 'var(--accent-primary)' }}>
          <Loader2 className="w-6 h-6 animate-spin" />
          <span className="font-medium">Loading SkillMap AI...</span>
        </div>
      </div>
    );
  }

  // -------------------- AUTHENTICATION VIEW --------------------
  if (!user) {
    return (
      <div
        className="min-h-screen flex flex-col justify-between relative overflow-hidden"
        style={{ backgroundColor: 'var(--bg-base)', color: 'var(--text-primary)' }}
      >
        <div className="pointer-events-none fixed inset-0">
          <div
            className="absolute -top-40 left-1/4 w-[620px] h-[620px] rounded-full blur-[140px]"
            style={{ backgroundColor: 'var(--accent-glow)' }}
          />
          <div
            className="absolute bottom-0 right-1/4 w-[520px] h-[520px] rounded-full blur-[140px]"
            style={{ backgroundColor: 'var(--accent-glow-2)' }}
          />
        </div>

        <header className="relative z-10 max-w-7xl w-full mx-auto px-6 py-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div
              className="w-10 h-10 rounded-xl flex items-center justify-center shadow-lg"
              style={{
                background: 'linear-gradient(135deg, var(--accent-primary), var(--accent-secondary))',
                color: 'var(--btn-text)',
              }}
            >
              <Compass className="w-6 h-6 stroke-[2.2]" />
            </div>
            <div>
              <span className="text-xl font-bold tracking-tight font-display">SkillMap AI</span>
              <span
                className="ml-2 text-xs px-2.5 py-0.5 rounded-full font-semibold border"
                style={{
                  backgroundColor: 'var(--accent-glow)',
                  color: 'var(--accent-primary)',
                  borderColor: 'var(--border-subtle)',
                }}
              >
                AI Studio
              </span>
            </div>
          </div>

          <ThemePicker />
        </header>

        <main className="relative z-10 max-w-7xl w-full mx-auto px-6 py-8 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div
              className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border text-xs font-semibold"
              style={{
                backgroundColor: 'var(--accent-glow)',
                borderColor: 'var(--border-subtle)',
                color: 'var(--accent-primary)',
              }}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>AI Skill-Tree Architect • English & বাংলা</span>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.1] font-display">
              Master any skill with the{' '}
              <span
                className="bg-clip-text text-transparent"
                style={{
                  backgroundImage: 'linear-gradient(90deg, var(--accent-primary), var(--accent-secondary))',
                }}
              >
                best free resources.
              </span>
            </h1>

            <p className="text-base max-w-xl leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              Pick a skill, your level, language (English or বাংলা), and timeline. SkillMap AI maps top-ranked YouTube
              videos and official docs into an interactive skill tree with a personal AI Tutor.
            </p>

            <div className="grid sm:grid-cols-3 gap-4 pt-2">
              <div
                className="p-4 rounded-2xl border"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <Youtube className="w-5 h-5 mb-2" style={{ color: 'var(--accent-primary)' }} />
                <div className="font-semibold text-sm">Top YouTube Videos</div>
                <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                  Ranked by views & likes.
                </p>
              </div>
              <div
                className="p-4 rounded-2xl border"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <GitBranch className="w-5 h-5 mb-2" style={{ color: 'var(--accent-secondary)' }} />
                <div className="font-semibold text-sm">Interactive Skill Map</div>
                <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                  Visual day-by-day node tree.
                </p>
              </div>
              <div
                className="p-4 rounded-2xl border"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <MessageSquare className="w-5 h-5 mb-2" style={{ color: 'var(--accent-success)' }} />
                <div className="font-semibold text-sm">24/7 AI Tutor</div>
                <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                  Instant code help & quizzes.
                </p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div
              className="p-7 sm:p-8 rounded-3xl border shadow-2xl backdrop-blur-xl"
              style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
            >
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-bold font-display">
                  {authMode === 'login' ? 'Welcome back' : 'Create account'}
                </h2>
                <div
                  className="flex rounded-xl p-1 border text-xs font-semibold"
                  style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                >
                  <button
                    type="button"
                    onClick={() => { setAuthMode('login'); setAuthError(''); }}
                    className="px-3 py-1.5 rounded-lg transition cursor-pointer"
                    style={
                      authMode === 'login'
                        ? { backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }
                        : { color: 'var(--text-secondary)' }
                    }
                  >
                    Log In
                  </button>
                  <button
                    type="button"
                    onClick={() => { setAuthMode('register'); setAuthError(''); }}
                    className="px-3 py-1.5 rounded-lg transition cursor-pointer"
                    style={
                      authMode === 'register'
                        ? { backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }
                        : { color: 'var(--text-secondary)' }
                    }
                  >
                    Sign Up
                  </button>
                </div>
              </div>

              {authError && (
                <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">
                  {authError}
                </div>
              )}

              <form onSubmit={handleAuthSubmit} className="space-y-4">
                {authMode === 'register' && (
                  <div>
                    <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                      Name
                    </label>
                    <div className="relative">
                      <UserIcon className="w-4 h-4 absolute left-3.5 top-3" style={{ color: 'var(--text-muted)' }} />
                      <input
                        type="text"
                        required
                        placeholder="Alex Rivera"
                        value={authForm.name}
                        onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl border text-sm focus:outline-none"
                        style={{
                          backgroundColor: 'var(--bg-input)',
                          borderColor: 'var(--border-subtle)',
                          color: 'var(--text-primary)',
                        }}
                      />
                    </div>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                    Email
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 absolute left-3.5 top-3" style={{ color: 'var(--text-muted)' }} />
                    <input
                      type="email"
                      required
                      placeholder="you@example.com"
                      value={authForm.email}
                      onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border text-sm focus:outline-none"
                      style={{
                        backgroundColor: 'var(--bg-input)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 absolute left-3.5 top-3" style={{ color: 'var(--text-muted)' }} />
                    <input
                      type="password"
                      required
                      minLength={6}
                      placeholder="••••••••"
                      value={authForm.password}
                      onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border text-sm focus:outline-none"
                      style={{
                        backgroundColor: 'var(--bg-input)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={authSubmitting}
                  className="w-full py-3 rounded-xl font-bold text-sm shadow-lg transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                  style={{
                    backgroundColor: 'var(--accent-primary)',
                    color: 'var(--btn-text)',
                  }}
                >
                  {authSubmitting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <>
                      <span>{authMode === 'login' ? 'Sign In' : 'Create Account'}</span>
                      <ChevronRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </form>

              <div className="my-5 flex items-center gap-3">
                <div className="h-px flex-1" style={{ backgroundColor: 'var(--border-subtle)' }} />
                <span className="text-[11px] uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
                  or
                </span>
                <div className="h-px flex-1" style={{ backgroundColor: 'var(--border-subtle)' }} />
              </div>

              <button
                type="button"
                onClick={handleQuickDemoLogin}
                disabled={authSubmitting}
                className="w-full py-2.5 rounded-xl border text-xs font-semibold transition flex items-center justify-center gap-2 cursor-pointer"
                style={{
                  backgroundColor: 'var(--bg-elevated)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-primary)',
                }}
              >
                <Sparkles className="w-3.5 h-3.5" style={{ color: 'var(--accent-secondary)' }} />
                <span>Instant Demo Login</span>
              </button>
            </div>
          </div>
        </main>

        <footer
          className="relative z-10 max-w-7xl w-full mx-auto px-6 py-4 text-xs flex justify-between"
          style={{ color: 'var(--text-muted)' }}
        >
          <span>SkillMap AI</span>
          <span>FastAPI • React • AI Learning Engine</span>
        </footer>
      </div>
    );
  }

  const daysPlan = activeModule?.curriculum?.days_plan || [];
  const currentDayObj = daysPlan.find((d) => d.day === activeDay) || daysPlan[0] || null;
  const completedDays = activeModule?.progress?.completed_days || [];
  const completedResources = activeModule?.progress?.completed_resources || [];
  const activeModelObj =
    aiModels.find((m) => m.id === selectedModel) || {
      id: selectedModel,
      label: selectedModel,
      badge: 'Active',
    };

  return (
    <div className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--bg-base)', color: 'var(--text-primary)' }}>
      {/* Top Header Bar */}
      <header
        className="sticky top-0 z-30 h-16 backdrop-blur-md border-b px-4 sm:px-6 flex items-center justify-between"
        style={{ backgroundColor: 'var(--bg-base)', borderColor: 'var(--border-subtle)' }}
      >
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => setView('dashboard')}
            className="flex items-center gap-2.5 text-left cursor-pointer group"
          >
            <div
              className="w-9 h-9 rounded-xl flex items-center justify-center shadow-md group-hover:scale-105 transition"
              style={{
                background: 'linear-gradient(135deg, var(--accent-primary), var(--accent-secondary))',
                color: 'var(--btn-text)',
              }}
            >
              <Compass className="w-5 h-5 stroke-[2.2]" />
            </div>
            <span className="font-bold text-base tracking-tight font-display">SkillMap AI</span>
          </button>

          <nav
            className="hidden md:flex items-center gap-1 ml-4 pl-4 border-l"
            style={{ borderColor: 'var(--border-subtle)' }}
          >
            <button
              type="button"
              onClick={() => setView('dashboard')}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer"
              style={
                view === 'dashboard'
                  ? { backgroundColor: 'var(--bg-elevated)', color: 'var(--text-primary)' }
                  : { color: 'var(--text-secondary)' }
              }
            >
              My Paths ({modules.length})
            </button>
            <button
              type="button"
              onClick={() => setView('generator')}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5 cursor-pointer"
              style={
                view === 'generator'
                  ? {
                      backgroundColor: 'var(--accent-glow)',
                      color: 'var(--accent-primary)',
                    }
                  : { color: 'var(--text-secondary)' }
              }
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New Module</span>
            </button>
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <ThemePicker />

          <div className="relative" ref={modelMenuRef}>
            <button
              type="button"
              onClick={() => setShowModelMenu((prev) => !prev)}
              title={`Active AI Model: ${activeModelObj.label} (${backendHasKey ? '.env API key loaded' : 'GEMINI_API_KEY not set in .env'})`}
              className="px-3 py-1.5 rounded-xl text-xs font-semibold border transition flex items-center gap-1.5 cursor-pointer"
              style={{
                backgroundColor: 'var(--bg-surface)',
                borderColor: showModelMenu ? 'var(--accent-primary)' : 'var(--border-subtle)',
                color: 'var(--text-primary)',
              }}
            >
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{
                  backgroundColor: backendHasKey ? 'var(--accent-success)' : 'var(--accent-secondary)',
                }}
              />
              <Cpu className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-primary)' }} />
              <span className="max-w-[130px] sm:max-w-[170px] truncate">{activeModelObj.label}</span>
              <ChevronDown
                className={`w-3.5 h-3.5 shrink-0 transition-transform ${showModelMenu ? 'rotate-180' : ''}`}
                style={{ color: 'var(--text-secondary)' }}
              />
            </button>

            {showModelMenu && (
              <div
                className="absolute right-0 mt-2 w-72 sm:w-80 rounded-2xl border shadow-2xl overflow-hidden z-50"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  borderColor: 'var(--border-subtle)',
                }}
              >
                <div
                  className="px-3.5 py-2.5 border-b flex items-center justify-between gap-2"
                  style={{
                    backgroundColor: 'var(--bg-elevated)',
                    borderColor: 'var(--border-subtle)',
                  }}
                >
                  <span className="text-xs font-bold font-display">AI Model</span>
                  <span
                    className="text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-1"
                    style={{
                      backgroundColor: 'var(--bg-surface)',
                      color: backendHasKey ? 'var(--accent-success)' : 'var(--accent-secondary)',
                    }}
                  >
                    <span
                      className="w-1.5 h-1.5 rounded-full"
                      style={{
                        backgroundColor: backendHasKey ? 'var(--accent-success)' : 'var(--accent-secondary)',
                      }}
                    />
                    {backendHasKey ? '.env Key Ready' : 'Set key in .env'}
                  </span>
                </div>

                {!backendHasKey && (
                  <div
                    className="px-3.5 py-2 text-[11px] border-b"
                    style={{
                      backgroundColor: 'rgba(245, 158, 11, 0.08)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    Add <code className="font-mono font-semibold">GEMINI_API_KEY</code> in{' '}
                    <code className="font-mono font-semibold">backend/.env</code> for live AI responses.
                  </div>
                )}

                <div className="p-1.5 max-h-80 overflow-y-auto space-y-1">
                  {aiModels.map((m) => {
                    const isSelected = m.id === selectedModel;
                    return (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => handleSelectModel(m.id)}
                        className="w-full p-2.5 rounded-xl border text-left transition flex items-start justify-between gap-2 cursor-pointer"
                        style={
                          isSelected
                            ? {
                                backgroundColor: 'var(--accent-glow)',
                                borderColor: 'var(--accent-primary)',
                              }
                            : {
                                backgroundColor: 'transparent',
                                borderColor: 'transparent',
                              }
                        }
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5">
                            <span className="text-xs font-bold truncate">{m.label}</span>
                            {m.badge && (
                              <span
                                className="text-[10px] font-bold px-1.5 py-0.2 rounded-md shrink-0"
                                style={{
                                  backgroundColor: 'var(--bg-elevated)',
                                  color: isSelected ? 'var(--accent-primary)' : 'var(--text-secondary)',
                                }}
                              >
                                {m.badge}
                              </span>
                            )}
                          </div>
                          {m.description && (
                            <p className="text-[11px] mt-0.5 line-clamp-1" style={{ color: 'var(--text-secondary)' }}>
                              {m.description}
                            </p>
                          )}
                          <div className="text-[10px] font-mono mt-0.5 truncate" style={{ color: 'var(--text-muted)' }}>
                            {m.id}
                          </div>
                        </div>

                        {isSelected && (
                          <Check className="w-4 h-4 shrink-0 mt-0.5" style={{ color: 'var(--accent-primary)' }} />
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <div
            className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-secondary)',
            }}
          >
            <UserIcon className="w-3.5 h-3.5" style={{ color: 'var(--accent-primary)' }} />
            <span className="font-medium truncate max-w-[110px]">{user.name}</span>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            title="Log Out"
            className="p-2 rounded-xl border transition cursor-pointer hover:opacity-80"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-secondary)',
            }}
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* -------------------- VIEW 1: SAVED MODULES BENTO DASHBOARD -------------------- */}
      {view === 'dashboard' && (
        <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-8 flex-1">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8">
            <div>
              <h1 className="text-2xl font-bold font-display">My Learning Paths</h1>
              <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                Continue your saved skill trees or create a new module.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setView('generator')}
              className="px-4 py-2.5 rounded-xl font-bold text-xs shadow-lg transition flex items-center gap-2 self-start cursor-pointer"
              style={{
                backgroundColor: 'var(--accent-primary)',
                color: 'var(--btn-text)',
              }}
            >
              <Sparkles className="w-4 h-4" />
              <span>New Learning Path</span>
            </button>
          </div>

          {modules.length === 0 ? (
            <div
              className="rounded-3xl border p-10 text-center max-w-lg mx-auto my-8"
              style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
            >
              <div
                className="w-12 h-12 rounded-2xl border flex items-center justify-center mx-auto mb-3"
                style={{
                  backgroundColor: 'var(--accent-glow)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--accent-primary)',
                }}
              >
                <Compass className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-bold font-display">No modules yet</h2>
              <p className="text-xs mt-1.5" style={{ color: 'var(--text-secondary)' }}>
                Generate your first personalized skill map with top YouTube videos & official docs.
              </p>
              <button
                type="button"
                onClick={() => setView('generator')}
                className="mt-5 px-5 py-2.5 rounded-xl font-bold text-xs transition inline-flex items-center gap-2 cursor-pointer"
                style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }}
              >
                <Plus className="w-4 h-4" />
                <span>Create Module</span>
              </button>
            </div>
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
              {modules.map((mod) => {
                const lastDay = mod.progress?.last_active_day || 1;
                const modCompletedDays = mod.progress?.completed_days || [];
                return (
                  <div
                    key={mod.id}
                    onClick={() => openModule(mod.id)}
                    className="group rounded-3xl border p-5 transition flex flex-col justify-between cursor-pointer shadow-lg hover:-translate-y-0.5"
                    style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-3">
                        <div className="flex items-center gap-1.5">
                          <span
                            className="px-2.5 py-0.5 rounded-full text-xs font-bold"
                            style={{
                              backgroundColor: 'var(--accent-glow)',
                              color: 'var(--accent-primary)',
                            }}
                          >
                            {mod.skill}
                          </span>
                          <span
                            className="px-2 py-0.5 rounded-full text-[10px] font-bold"
                            style={{
                              backgroundColor: 'var(--bg-elevated)',
                              color: 'var(--accent-secondary)',
                            }}
                          >
                            {mod.language === 'Bangla' ? 'বাংলা' : 'EN'}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span
                            className="px-2 py-0.5 rounded-full text-[11px] font-medium"
                            style={{
                              backgroundColor: 'var(--bg-elevated)',
                              color: 'var(--text-secondary)',
                            }}
                          >
                            {mod.level}
                          </span>
                          <button
                            type="button"
                            onClick={(e) => handleDeleteModule(e, mod.id)}
                            title="Delete"
                            className="p-1 rounded-lg hover:text-rose-400 transition"
                            style={{ color: 'var(--text-muted)' }}
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      <h3 className="text-base font-bold font-display line-clamp-1">{mod.title}</h3>

                      {/* Mini Node Strip Preview on Card */}
                      <div className="mt-4 flex items-center gap-1 overflow-hidden">
                        {Array.from({ length: Math.min(mod.days, 10) }).map((_, i) => {
                          const dNum = i + 1;
                          const done = modCompletedDays.includes(dNum);
                          const isCurr = dNum === lastDay;
                          return (
                            <React.Fragment key={dNum}>
                              <div
                                className="w-5 h-5 rounded-full text-[10px] font-bold flex items-center justify-center shrink-0 border"
                                style={
                                  done
                                    ? {
                                        backgroundColor: 'var(--accent-success)',
                                        borderColor: 'var(--accent-success)',
                                        color: 'var(--btn-text)',
                                      }
                                    : isCurr
                                    ? {
                                        backgroundColor: 'var(--accent-glow)',
                                        borderColor: 'var(--accent-primary)',
                                        color: 'var(--accent-primary)',
                                      }
                                    : {
                                        backgroundColor: 'var(--bg-input)',
                                        borderColor: 'var(--border-subtle)',
                                        color: 'var(--text-muted)',
                                      }
                                }
                              >
                                {done ? '✓' : dNum}
                              </div>
                              {i < Math.min(mod.days, 10) - 1 && (
                                <div
                                  className="h-0.5 flex-1 min-w-[6px]"
                                  style={{
                                    backgroundColor: done ? 'var(--accent-success)' : 'var(--border-subtle)',
                                  }}
                                />
                              )}
                            </React.Fragment>
                          );
                        })}
                        {mod.days > 10 && (
                          <span className="text-[10px] ml-1" style={{ color: 'var(--text-muted)' }}>
                            +{mod.days - 10}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="mt-5 pt-3.5 border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                      <div className="flex items-center justify-between text-xs mb-2">
                        <span className="flex items-center gap-1" style={{ color: 'var(--text-secondary)' }}>
                          <Clock className="w-3.5 h-3.5" style={{ color: 'var(--accent-secondary)' }} />
                          {mod.days} Days
                        </span>
                        <span className="font-bold" style={{ color: 'var(--accent-success)' }}>
                          {mod.completion_pct}%
                        </span>
                      </div>

                      <div
                        className="w-full h-1.5 rounded-full overflow-hidden"
                        style={{ backgroundColor: 'var(--bg-elevated)' }}
                      >
                        <div
                          className="h-full transition-all duration-300"
                          style={{
                            width: `${mod.completion_pct}%`,
                            background: 'linear-gradient(90deg, var(--accent-primary), var(--accent-success))',
                          }}
                        />
                      </div>

                      <div
                        className="mt-3 flex items-center justify-between text-xs font-bold"
                        style={{ color: 'var(--accent-primary)' }}
                      >
                        <span>Resume Day {lastDay}</span>
                        <ChevronRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </main>
      )}

      {/* -------------------- VIEW 2: AI LEARNING MODULE GENERATOR (FULL-WIDTH 2-COLUMN STUDIO) -------------------- */}
      {view === 'generator' && (
        <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-8 flex-1">
          {modules.length > 0 && (
            <button
              type="button"
              onClick={() => setView('dashboard')}
              className="mb-5 text-xs flex items-center gap-1.5 cursor-pointer hover:opacity-80"
              style={{ color: 'var(--text-secondary)' }}
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Back to My Paths</span>
            </button>
          )}

          <div className="grid lg:grid-cols-12 gap-8 items-start">
            {/* LEFT 7 COLS: MODULE CONFIGURATION FORM */}
            <div
              className="lg:col-span-7 rounded-3xl border p-6 sm:p-8 shadow-2xl"
              style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
            >
              <div className="flex items-center gap-3 mb-6">
                <div
                  className="w-9 h-9 rounded-2xl border flex items-center justify-center"
                  style={{
                    backgroundColor: 'var(--accent-glow)',
                    borderColor: 'var(--border-subtle)',
                    color: 'var(--accent-primary)',
                  }}
                >
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h1 className="text-xl font-bold font-display">Create Learning Module</h1>
                  <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                    Curated from top YouTube videos & official docs
                  </p>
                </div>
              </div>

              {genError && (
                <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">
                  {genError}
                </div>
              )}

              <form onSubmit={handleGenerateModule} className="space-y-6">
                {/* Skill */}
                <div>
                  <label
                    className="block text-xs font-bold uppercase tracking-wider mb-2"
                    style={{ color: 'var(--accent-primary)' }}
                  >
                    Skill
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., Python, C++, Rust, React..."
                    value={genForm.skill}
                    onChange={(e) => setGenForm({ ...genForm, skill: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl border text-sm font-medium focus:outline-none"
                    style={{
                      backgroundColor: 'var(--bg-input)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-primary)',
                    }}
                  />

                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {POPULAR_SKILLS.map((s) => {
                      const active = genForm.skill.toLowerCase() === s.name.toLowerCase();
                      return (
                        <button
                          key={s.name}
                          type="button"
                          onClick={() => setGenForm({ ...genForm, skill: s.name })}
                          className="px-2.5 py-1 rounded-xl text-xs font-semibold border transition cursor-pointer"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--accent-primary)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--btn-text)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-input)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          {s.name}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Level */}
                <div>
                  <label
                    className="block text-xs font-bold uppercase tracking-wider mb-2"
                    style={{ color: 'var(--accent-primary)' }}
                  >
                    Level
                  </label>
                  <div className="grid sm:grid-cols-3 gap-2.5">
                    {LEVELS.map((lvl) => {
                      const active = genForm.level === lvl.id;
                      return (
                        <button
                          key={lvl.id}
                          type="button"
                          onClick={() => setGenForm({ ...genForm, level: lvl.id })}
                          className="p-3.5 rounded-2xl border text-left transition cursor-pointer"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--accent-glow)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--text-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-input)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-xs">{lvl.label}</span>
                            {active && (
                              <CheckCircle2 className="w-3.5 h-3.5" style={{ color: 'var(--accent-primary)' }} />
                            )}
                          </div>
                          <p className="text-[11px] mt-1 opacity-80">{lvl.desc}</p>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Resource Language (English / Bangla) */}
                <div>
                  <label
                    className="block text-xs font-bold uppercase tracking-wider mb-2"
                    style={{ color: 'var(--accent-primary)' }}
                  >
                    Resource Language
                  </label>
                  <div className="grid sm:grid-cols-2 gap-2.5">
                    {LANGUAGES.map((lang) => {
                      const active = genForm.language === lang.id;
                      return (
                        <button
                          key={lang.id}
                          type="button"
                          onClick={() => setGenForm({ ...genForm, language: lang.id })}
                          className="p-3.5 rounded-2xl border text-left transition cursor-pointer"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--accent-glow)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--text-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-input)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-xs">{lang.label}</span>
                            {active && (
                              <CheckCircle2 className="w-3.5 h-3.5" style={{ color: 'var(--accent-primary)' }} />
                            )}
                          </div>
                          <p className="text-[11px] mt-1 opacity-80">{lang.desc}</p>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Duration & Pace */}
                <div className="grid sm:grid-cols-2 gap-5">
                  <div>
                    <label
                      className="block text-xs font-bold uppercase tracking-wider mb-2"
                      style={{ color: 'var(--accent-primary)' }}
                    >
                      Duration: <span style={{ color: 'var(--text-primary)' }}>{genForm.days} Days</span>
                    </label>
                    <div className="flex items-center gap-1.5 mb-2.5">
                      {DAY_PRESETS.map((d) => {
                        const active = Number(genForm.days) === d;
                        return (
                          <button
                            key={d}
                            type="button"
                            onClick={() => setGenForm({ ...genForm, days: d })}
                            className="px-2.5 py-1.5 rounded-xl text-xs font-bold border transition cursor-pointer"
                            style={
                              active
                                ? {
                                    backgroundColor: 'var(--accent-glow)',
                                    borderColor: 'var(--accent-primary)',
                                    color: 'var(--accent-primary)',
                                  }
                                : {
                                    backgroundColor: 'var(--bg-input)',
                                    borderColor: 'var(--border-subtle)',
                                    color: 'var(--text-secondary)',
                                  }
                            }
                          >
                            {d}d
                          </button>
                        );
                      })}
                    </div>
                    <input
                      type="range"
                      min={3}
                      max={30}
                      value={genForm.days}
                      onChange={(e) => setGenForm({ ...genForm, days: Number(e.target.value) })}
                      className="w-full cursor-pointer"
                      style={{ accentColor: 'var(--accent-primary)' }}
                    />
                  </div>

                  <div>
                    <label
                      className="block text-xs font-bold uppercase tracking-wider mb-2"
                      style={{ color: 'var(--accent-primary)' }}
                    >
                      Daily Time
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {['1 hour', '2 hours', '3+ hours'].map((hr) => {
                        const active = genForm.daily_hours === hr;
                        return (
                          <button
                            key={hr}
                            type="button"
                            onClick={() => setGenForm({ ...genForm, daily_hours: hr })}
                            className="py-2 px-2.5 rounded-xl text-xs font-bold border transition cursor-pointer"
                            style={
                              active
                                ? {
                                    backgroundColor: 'var(--accent-glow)',
                                    borderColor: 'var(--accent-primary)',
                                    color: 'var(--accent-primary)',
                                  }
                                : {
                                    backgroundColor: 'var(--bg-input)',
                                    borderColor: 'var(--border-subtle)',
                                    color: 'var(--text-secondary)',
                                  }
                            }
                          >
                            {hr}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>

                {/* Goal */}
                <div>
                  <label
                    className="block text-xs font-bold uppercase tracking-wider mb-1.5"
                    style={{ color: 'var(--accent-primary)' }}
                  >
                    Goal <span className="font-normal opacity-70">(optional)</span>
                  </label>
                  <input
                    type="text"
                    placeholder="e.g., Interviews, backend APIs, projects..."
                    value={genForm.goal}
                    onChange={(e) => setGenForm({ ...genForm, goal: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl border text-xs focus:outline-none"
                    style={{
                      backgroundColor: 'var(--bg-input)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-primary)',
                    }}
                  />
                </div>

                <button
                  type="submit"
                  disabled={generating}
                  className="w-full py-3.5 rounded-2xl font-bold text-sm shadow-xl transition flex items-center justify-center gap-2.5 cursor-pointer disabled:opacity-60"
                  style={{
                    background: 'linear-gradient(90deg, var(--accent-primary), var(--accent-secondary))',
                    color: 'var(--btn-text)',
                  }}
                >
                  {generating ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>{genStage || 'Building Module...'}</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4" />
                      <span>
                        Generate {genForm.days}-Day {genForm.skill} Module ({genForm.language === 'Bangla' ? 'বাংলা' : 'EN'})
                      </span>
                    </>
                  )}
                </button>
              </form>
            </div>

            {/* RIGHT 5 COLS: LIVE SKILL-TREE BLUEPRINT PREVIEW & QUICK TEMPLATES */}
            <div className="lg:col-span-5 space-y-5">
              <div
                className="rounded-3xl border p-6 shadow-xl"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center justify-between mb-4">
                  <span
                    className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-full"
                    style={{ backgroundColor: 'var(--accent-glow)', color: 'var(--accent-primary)' }}
                  >
                    Live Skill-Map Blueprint
                  </span>
                  <span
                    className="text-xs font-bold px-2.5 py-0.5 rounded-full"
                    style={{ backgroundColor: 'var(--bg-elevated)', color: 'var(--accent-secondary)' }}
                  >
                    {genForm.language === 'Bangla' ? 'বাংলা' : 'English'}
                  </span>
                </div>

                <h2 className="text-xl font-bold font-display">
                  {genForm.days}-Day {genForm.level} {genForm.skill || 'Skill'} Path
                </h2>

                {/* Interactive Node Chain Preview */}
                <div
                  className="my-4 p-3.5 rounded-2xl border flex items-center justify-between"
                  style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                >
                  {Array.from({ length: Math.min(genForm.days, 7) }).map((_, idx) => (
                    <React.Fragment key={idx}>
                      <div className="flex flex-col items-center gap-1">
                        <div
                          className="w-7 h-7 rounded-full text-[11px] font-bold flex items-center justify-center border"
                          style={
                            idx === 0
                              ? {
                                  backgroundColor: 'var(--accent-primary)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--btn-text)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          D{idx + 1}
                        </div>
                      </div>
                      {idx < Math.min(genForm.days, 7) - 1 && (
                        <div className="h-0.5 flex-1 mx-1" style={{ backgroundColor: 'var(--border-subtle)' }} />
                      )}
                    </React.Fragment>
                  ))}
                </div>

                {/* Metrics Row */}
                <div className="grid grid-cols-3 gap-2.5 mb-5">
                  <div
                    className="p-3 rounded-2xl border text-center"
                    style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div className="text-base font-bold font-display" style={{ color: 'var(--accent-primary)' }}>
                      {genForm.days} Nodes
                    </div>
                    <div className="text-[10px]" style={{ color: 'var(--text-secondary)' }}>
                      Skill Tree
                    </div>
                  </div>
                  <div
                    className="p-3 rounded-2xl border text-center"
                    style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div className="text-base font-bold font-display" style={{ color: 'var(--accent-secondary)' }}>
                      {genForm.daily_hours}
                    </div>
                    <div className="text-[10px]" style={{ color: 'var(--text-secondary)' }}>
                      Daily Pace
                    </div>
                  </div>
                  <div
                    className="p-3 rounded-2xl border text-center"
                    style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div className="text-base font-bold font-display" style={{ color: 'var(--accent-success)' }}>
                      100% Free
                    </div>
                    <div className="text-[10px]" style={{ color: 'var(--text-secondary)' }}>
                      Top Resources
                    </div>
                  </div>
                </div>

                <div className="space-y-2.5 pt-4 border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                  <div className="flex items-center gap-2.5 text-xs">
                    <Youtube className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-primary)' }} />
                    <span>Top-viewed {genForm.language} YouTube lectures</span>
                  </div>
                  <div className="flex items-center gap-2.5 text-xs">
                    <FileText className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-secondary)' }} />
                    <span>Official {genForm.skill || 'skill'} documentation & open books</span>
                  </div>
                  <div className="flex items-center gap-2.5 text-xs">
                    <GitBranch className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-success)' }} />
                    <span>Interactive visual skill-tree roadmap & AI Tutor</span>
                  </div>
                </div>
              </div>

              {/* Quick Preset Templates Card */}
              <div
                className="rounded-3xl border p-6"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="text-xs font-bold uppercase tracking-wider mb-3" style={{ color: 'var(--text-secondary)' }}>
                  1-Click Popular Presets
                </div>
                <div className="grid sm:grid-cols-2 gap-2.5">
                  {[
                    { skill: 'Python', level: 'Beginner', days: 7, lang: 'Bangla', tag: 'বাংলা • 7d' },
                    { skill: 'C++', level: 'Beginner', days: 14, lang: 'English', tag: 'EN • 14d' },
                    { skill: 'React', level: 'Intermediate', days: 7, lang: 'Bangla', tag: 'বাংলা • 7d' },
                    { skill: 'DSA', level: 'Intermediate', days: 21, lang: 'English', tag: 'EN • 21d' },
                  ].map((preset, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() =>
                        setGenForm({
                          ...genForm,
                          skill: preset.skill,
                          level: preset.level,
                          days: preset.days,
                          language: preset.lang,
                        })
                      }
                      className="p-3 rounded-2xl border text-left transition cursor-pointer hover:opacity-90"
                      style={{ backgroundColor: 'var(--bg-input)', borderColor: 'var(--border-subtle)' }}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-xs">{preset.skill}</span>
                        <span
                          className="text-[10px] font-bold px-2 py-0.5 rounded-full"
                          style={{ backgroundColor: 'var(--accent-glow)', color: 'var(--accent-primary)' }}
                        >
                          {preset.tag}
                        </span>
                      </div>
                      <div className="text-[11px] mt-1" style={{ color: 'var(--text-secondary)' }}>
                        {preset.level} Track
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </main>
      )}

      {/* -------------------- VIEW 3: BENTO WORKSPACE + INTERACTIVE SKILL-TREE ROADMAP -------------------- */}
      {view === 'course' && activeModule && currentDayObj && (
        <div className="flex-1 flex flex-col lg:flex-row min-h-[calc(100vh-4rem)] overflow-hidden">
          {/* LEFT SIDEBAR: COLLAPSIBLE SKILL-TREE TIMELINE */}
          <aside
            className={`border-b lg:border-b-0 lg:border-r flex flex-col justify-between overflow-y-auto lg:max-h-[calc(100vh-4rem)] shrink-0 transition-all duration-200 ${
              sidebarOpen ? 'w-full lg:w-72 p-4' : 'w-full lg:w-16 p-2.5 items-center'
            }`}
            style={{ backgroundColor: 'var(--bg-base)', borderColor: 'var(--border-subtle)' }}
          >
            {sidebarOpen ? (
              <div className="w-full">
                <div className="flex items-center justify-between mb-3">
                  <button
                    type="button"
                    onClick={() => setView('dashboard')}
                    className="text-xs flex items-center gap-1.5 cursor-pointer hover:opacity-80"
                    style={{ color: 'var(--text-secondary)' }}
                  >
                    <ArrowLeft className="w-3.5 h-3.5" />
                    <span>Saved Modules</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setSidebarOpen(false)}
                    title="Collapse Roadmap Sidebar"
                    className="hidden lg:flex p-1.5 rounded-lg border transition cursor-pointer hover:opacity-80"
                    style={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    <PanelLeftClose className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* Course Bento Summary Card */}
                <div
                  className="p-3.5 rounded-2xl border mb-4"
                  style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span
                      className="text-[10px] font-bold px-2 py-0.5 rounded-full"
                      style={{ backgroundColor: 'var(--accent-glow)', color: 'var(--accent-primary)' }}
                    >
                      {activeModule.skill} • {activeModule.level}
                    </span>
                    <span className="text-xs font-bold" style={{ color: 'var(--accent-success)' }}>
                      {activeModule.completion_pct}%
                    </span>
                  </div>
                  <h2 className="font-bold text-xs truncate font-display">{activeModule.title}</h2>

                  <div
                    className="w-full h-1.5 rounded-full overflow-hidden mt-2"
                    style={{ backgroundColor: 'var(--bg-elevated)' }}
                  >
                    <div
                      className="h-full transition-all duration-300"
                      style={{
                        width: `${activeModule.completion_pct}%`,
                        background: 'linear-gradient(90deg, var(--accent-primary), var(--accent-success))',
                      }}
                    />
                  </div>
                </div>

                {/* Connected Vertical Node Tree */}
                <div className="relative pl-1">
                  {daysPlan.map((d, idx) => {
                    const isDone = completedDays.includes(d.day);
                    const isCurrent = d.day === activeDay;
                    const shortTitle = d.title.replace(/^[^:]+:\s*/, '');
                    const isLast = idx === daysPlan.length - 1;

                    return (
                      <div key={d.day} className="relative flex items-start gap-2.5 pb-2.5">
                        {!isLast && (
                          <div
                            className="absolute left-[13px] top-7 bottom-0 w-0.5 transition-colors"
                            style={{
                              backgroundColor: isDone ? 'var(--accent-success)' : 'var(--border-subtle)',
                            }}
                          />
                        )}

                        <button
                          type="button"
                          onClick={() => toggleDayCompleted(d.day)}
                          title={isDone ? 'Completed (click to undo)' : 'Click to mark complete'}
                          className="relative z-10 w-7 h-7 rounded-full text-[11px] font-bold flex items-center justify-center shrink-0 border-2 transition cursor-pointer"
                          style={
                            isDone
                              ? {
                                  backgroundColor: 'var(--accent-success)',
                                  borderColor: 'var(--accent-success)',
                                  color: 'var(--btn-text)',
                                }
                              : isCurrent
                              ? {
                                  backgroundColor: 'var(--accent-primary)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--btn-text)',
                                  boxShadow: '0 0 0 3px var(--accent-glow)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          {isDone ? <Check className="w-3.5 h-3.5 stroke-[3]" /> : d.day}
                        </button>

                        <div
                          onClick={() => {
                            setActiveDay(d.day);
                            setCourseMode('lesson');
                          }}
                          className="flex-1 min-w-0 px-2.5 py-2 rounded-xl border transition cursor-pointer"
                          style={
                            isCurrent
                              ? {
                                  backgroundColor: 'var(--accent-glow)',
                                  borderColor: 'var(--accent-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--border-subtle)',
                                }
                          }
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] font-bold uppercase" style={{ color: 'var(--accent-primary)' }}>
                              Day {d.day}
                            </span>
                            <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                              {d.estimated_time}
                            </span>
                          </div>
                          <div className={`text-xs font-medium truncate mt-0.5 ${isDone ? 'line-through opacity-55' : ''}`}>
                            {shortTitle}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              /* Slim Collapsed Rail */
              <div className="w-full flex lg:flex-col items-center gap-2">
                <button
                  type="button"
                  onClick={() => setSidebarOpen(true)}
                  title="Expand Roadmap Sidebar"
                  className="p-2 rounded-xl border transition cursor-pointer hover:opacity-80"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    borderColor: 'var(--border-subtle)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <PanelLeftOpen className="w-4 h-4" />
                </button>
                <div className="flex lg:flex-col items-center gap-1.5 overflow-x-auto lg:overflow-y-auto py-1">
                  {daysPlan.map((d) => {
                    const isDone = completedDays.includes(d.day);
                    const isCurrent = d.day === activeDay;
                    return (
                      <button
                        key={d.day}
                        type="button"
                        onClick={() => {
                          setActiveDay(d.day);
                          setCourseMode('lesson');
                        }}
                        title={`Day ${d.day}: ${d.title}`}
                        className="w-8 h-8 rounded-xl text-[11px] font-bold flex items-center justify-center shrink-0 border transition cursor-pointer"
                        style={
                          isCurrent
                            ? {
                                backgroundColor: 'var(--accent-primary)',
                                borderColor: 'var(--accent-primary)',
                                color: 'var(--btn-text)',
                              }
                            : isDone
                            ? {
                                backgroundColor: 'rgba(82, 183, 136, 0.18)',
                                borderColor: 'var(--accent-success)',
                                color: 'var(--accent-success)',
                              }
                            : {
                                backgroundColor: 'var(--bg-surface)',
                                borderColor: 'var(--border-subtle)',
                                color: 'var(--text-secondary)',
                              }
                        }
                      >
                        {isDone ? '✓' : `D${d.day}`}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </aside>

          {/* CENTER STAGE: CLEAN TABBED LESSON WORKSPACE OR 2D VISUAL SKILL-MAP */}
          <section className="flex-1 min-w-0 p-5 lg:p-6 overflow-y-auto lg:max-h-[calc(100vh-4rem)]">
            <div className="max-w-4xl mx-auto space-y-5">
              {/* Top Action Bar: Mode Switcher + Complete Day + AI Tutor Toggle */}
              <div
                className="p-2 rounded-2xl border flex flex-wrap items-center justify-between gap-2"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center gap-1">
                  {!sidebarOpen && (
                    <button
                      type="button"
                      onClick={() => setView('dashboard')}
                      className="px-2.5 py-1.5 rounded-xl text-xs font-medium flex items-center gap-1 cursor-pointer hover:opacity-80"
                      style={{ color: 'var(--text-secondary)' }}
                    >
                      <ArrowLeft className="w-3.5 h-3.5" />
                      <span className="hidden sm:inline">Modules</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setCourseMode('lesson')}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
                    style={
                      courseMode === 'lesson'
                        ? { backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }
                        : { color: 'var(--text-secondary)' }
                    }
                  >
                    <LayoutGrid className="w-3.5 h-3.5" />
                    <span>Day {currentDayObj.day} Lesson</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setCourseMode('map')}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
                    style={
                      courseMode === 'map'
                        ? { backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }
                        : { color: 'var(--text-secondary)' }
                    }
                  >
                    <GitBranch className="w-3.5 h-3.5" />
                    <span>Skill Map ({activeModule.days})</span>
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toggleDayCompleted(currentDayObj.day)}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold border transition flex items-center gap-1.5 cursor-pointer"
                    style={
                      completedDays.includes(currentDayObj.day)
                        ? {
                            backgroundColor: 'rgba(82, 183, 136, 0.15)',
                            borderColor: 'var(--accent-success)',
                            color: 'var(--accent-success)',
                          }
                        : {
                            backgroundColor: 'var(--bg-elevated)',
                            borderColor: 'var(--border-subtle)',
                            color: 'var(--text-primary)',
                          }
                    }
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>{completedDays.includes(currentDayObj.day) ? 'Day Completed' : 'Mark Complete'}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setTutorOpen(!tutorOpen)}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold border transition flex items-center gap-1.5 cursor-pointer"
                    style={
                      tutorOpen
                        ? {
                            backgroundColor: 'var(--accent-glow)',
                            borderColor: 'var(--accent-primary)',
                            color: 'var(--accent-primary)',
                          }
                        : {
                            backgroundColor: 'var(--bg-elevated)',
                            borderColor: 'var(--border-subtle)',
                            color: 'var(--text-secondary)',
                          }
                    }
                  >
                    {tutorOpen ? <PanelRightClose className="w-3.5 h-3.5" /> : <PanelRightOpen className="w-3.5 h-3.5" />}
                    <span>AI Tutor</span>
                  </button>
                </div>
              </div>

              {/* MODE A: INTERACTIVE 2D SKILL-TREE MAP CANVAS */}
              {courseMode === 'map' && (
                <div className="space-y-4 py-1">
                  <div className="flex items-center justify-between">
                    <div>
                      <h2 className="text-base font-bold font-display">Interactive Skill Tree</h2>
                      <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                        Click any node to jump into its videos, docs & lab
                      </p>
                    </div>
                    <div
                      className="px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5"
                      style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--accent-success)' }}
                    >
                      <Trophy className="w-3.5 h-3.5" />
                      <span>
                        {completedDays.length}/{activeModule.days} Unlocked
                      </span>
                    </div>
                  </div>

                  <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
                    {daysPlan.map((d) => {
                      const isDone = completedDays.includes(d.day);
                      const isCurrent = d.day === activeDay;
                      const shortTitle = d.title.replace(/^[^:]+:\s*/, '');
                      const ytCount = (d.resources || []).filter((r) => r.type?.includes('youtube')).length;
                      const docCount = (d.resources || []).filter((r) => r.type === 'documentation').length;

                      return (
                        <div
                          key={d.day}
                          onClick={() => {
                            setActiveDay(d.day);
                            setCourseMode('lesson');
                          }}
                          className="group p-4 rounded-2xl border-2 transition cursor-pointer hover:-translate-y-0.5 flex flex-col justify-between"
                          style={
                            isCurrent
                              ? {
                                  backgroundColor: 'var(--accent-glow)',
                                  borderColor: 'var(--accent-primary)',
                                }
                              : isDone
                              ? {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--accent-success)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--border-subtle)',
                                }
                          }
                        >
                          <div>
                            <div className="flex items-center justify-between mb-2">
                              <span
                                className="w-7 h-7 rounded-xl text-xs font-bold flex items-center justify-center"
                                style={
                                  isDone
                                    ? { backgroundColor: 'var(--accent-success)', color: 'var(--btn-text)' }
                                    : isCurrent
                                    ? { backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }
                                    : { backgroundColor: 'var(--bg-elevated)', color: 'var(--text-secondary)' }
                                }
                              >
                                {isDone ? '✓' : `D${d.day}`}
                              </span>
                              <span
                                className="text-[10px] font-bold px-2 py-0.5 rounded-full"
                                style={{
                                  backgroundColor: 'var(--bg-elevated)',
                                  color: isDone
                                    ? 'var(--accent-success)'
                                    : isCurrent
                                    ? 'var(--accent-primary)'
                                    : 'var(--text-muted)',
                                }}
                              >
                                {isDone ? 'Completed' : isCurrent ? 'Active' : d.estimated_time}
                              </span>
                            </div>

                            <h3 className="font-bold text-xs font-display line-clamp-2">{shortTitle}</h3>
                          </div>

                          <div
                            className="mt-3 pt-2.5 border-t flex items-center justify-between text-[11px]"
                            style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}
                          >
                            <div className="flex items-center gap-2">
                              <span className="flex items-center gap-1">
                                <Youtube className="w-3 h-3" style={{ color: 'var(--accent-primary)' }} />
                                {ytCount}
                              </span>
                              <span className="flex items-center gap-1">
                                <FileText className="w-3 h-3" style={{ color: 'var(--accent-secondary)' }} />
                                {docCount}
                              </span>
                            </div>
                            <span className="font-bold" style={{ color: 'var(--accent-primary)' }}>
                              Open →
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* MODE B: DECLUTTERED TABBED LESSON WORKSPACE */}
              {courseMode === 'lesson' && (
                <>
                  {/* Compact Day Header Card */}
                  <div
                    className="p-4 rounded-2xl border"
                    style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs font-bold">
                      <span style={{ color: 'var(--accent-primary)' }}>
                        Day {currentDayObj.day} of {activeModule.days}
                      </span>
                      <span className="text-[11px]" style={{ color: 'var(--accent-secondary)' }}>
                        ⏱ {currentDayObj.estimated_time}
                      </span>
                    </div>
                    <h1 className="text-lg sm:text-xl font-bold mt-1 font-display">
                      {currentDayObj.topic || currentDayObj.title.replace(/^[^:]+:\s*/, '')}
                    </h1>
                    {currentDayObj.objective && (
                      <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                        {currentDayObj.objective}
                      </p>
                    )}
                    {Array.isArray(currentDayObj.key_concepts) && currentDayObj.key_concepts.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 mt-3">
                        {currentDayObj.key_concepts.map((concept, cIdx) => (
                          <span
                            key={cIdx}
                            className="px-2.5 py-0.5 rounded-lg text-[10px] font-semibold"
                            style={{
                              backgroundColor: 'var(--bg-elevated)',
                              color: 'var(--text-secondary)',
                            }}
                          >
                            {concept}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Clean Sub-Navigation Tabs: Video & Docs | AI Study Guide | Lab & Notes */}
                  <div
                    className="flex items-center gap-1.5 border-b pb-2.5 overflow-x-auto"
                    style={{ borderColor: 'var(--border-subtle)' }}
                  >
                    {[
                      {
                        id: 'resources',
                        label: 'Video & Docs',
                        icon: Youtube,
                        count: (currentDayObj.resources || []).filter((r) => r.type !== 'ai_generated_doc').length,
                      },
                      {
                        id: 'guide',
                        label: 'AI Study Guide',
                        icon: BookOpen,
                      },
                      {
                        id: 'lab',
                        label: 'Daily Lab & Notes',
                        icon: Code2,
                      },
                    ].map((tab) => {
                      const Icon = tab.icon;
                      const active = lessonTab === tab.id;
                      return (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => setLessonTab(tab.id)}
                          className="px-3.5 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 whitespace-nowrap cursor-pointer border"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--accent-glow)',
                                  borderColor: 'var(--accent-primary)',
                                  color: 'var(--accent-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: 'var(--border-subtle)',
                                  color: 'var(--text-secondary)',
                                }
                          }
                        >
                          <Icon className="w-3.5 h-3.5" />
                          <span>{tab.label}</span>
                          {typeof tab.count === 'number' && (
                            <span
                              className="px-1.5 py-0.2 rounded-full text-[10px]"
                              style={{
                                backgroundColor: 'var(--bg-elevated)',
                                color: active ? 'var(--accent-primary)' : 'var(--text-muted)',
                              }}
                            >
                              {tab.count}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>

                  {/* TAB 1: VIDEO & OFFICIAL DOCS */}
                  {lessonTab === 'resources' && (
                    <div className="space-y-3">
                      {currentDayObj.video_status && currentDayObj.video_status.available === false && (
                        <div
                          className="p-3.5 rounded-2xl border text-xs flex items-start gap-2.5"
                          style={{
                            backgroundColor: 'rgba(245, 158, 11, 0.08)',
                            borderColor: 'rgba(245, 158, 11, 0.35)',
                            color: 'var(--text-primary)',
                          }}
                        >
                          <Youtube className="w-4 h-4 shrink-0 mt-0.5" style={{ color: 'var(--accent-secondary)' }} />
                          <div>
                            <div className="font-bold" style={{ color: 'var(--accent-secondary)' }}>
                              No verified video found for this topic
                            </div>
                            <p className="text-[11px] mt-0.5 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                              Use the official documentation links below or switch to the AI Study Guide tab.
                            </p>
                          </div>
                        </div>
                      )}

                      {embeddedVideoId && (
                        <div
                          className="rounded-2xl overflow-hidden border bg-black shadow-xl"
                          style={{ borderColor: 'var(--accent-primary)' }}
                        >
                          <div
                            className="px-3.5 py-2 flex items-center justify-between text-xs"
                            style={{ backgroundColor: 'var(--bg-surface)' }}
                          >
                            <span className="font-bold flex items-center gap-1.5" style={{ color: 'var(--accent-primary)' }}>
                              <Youtube className="w-4 h-4" />
                              Video Player
                            </span>
                            <button
                              type="button"
                              onClick={() => setEmbeddedVideoId(null)}
                              className="cursor-pointer px-2 py-0.5 rounded hover:opacity-80"
                              style={{ color: 'var(--text-secondary)' }}
                            >
                              Close ✕
                            </button>
                          </div>
                          <div className="aspect-video w-full">
                            <iframe
                              src={`https://www.youtube.com/embed/${embeddedVideoId}?autoplay=1`}
                              title="YouTube lecture"
                              className="w-full h-full"
                              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                              allowFullScreen
                            />
                          </div>
                        </div>
                      )}

                      <div className="space-y-2.5">
                        {(currentDayObj.resources || [])
                          .filter((res) => res.type !== 'ai_generated_doc')
                          .map((res) => {
                            const isYoutube = res.type === 'youtube' || res.type === 'youtube_search';
                            const isResDone = completedResources.includes(res.id);
                            const thumbUrl =
                              res.thumbnail ||
                              (res.video_id ? `https://i.ytimg.com/vi/${res.video_id}/hqdefault.jpg` : '');

                            return (
                              <div
                                key={res.id}
                                className="p-3.5 rounded-2xl border transition flex items-center justify-between gap-3"
                                style={{
                                  backgroundColor: 'var(--bg-surface)',
                                  borderColor: isResDone ? 'var(--accent-success)' : 'var(--border-subtle)',
                                }}
                              >
                                <div className="flex items-center gap-3 min-w-0 flex-1">
                                  <button
                                    type="button"
                                    onClick={() => toggleResourceCompleted(res.id)}
                                    className="transition cursor-pointer shrink-0"
                                    style={{ color: isResDone ? 'var(--accent-success)' : 'var(--text-muted)' }}
                                  >
                                    {isResDone ? <CheckCircle2 className="w-4 h-4" /> : <Circle className="w-4 h-4" />}
                                  </button>

                                  {thumbUrl ? (
                                    <div
                                      onClick={() =>
                                        setEmbeddedVideoId(embeddedVideoId === res.video_id ? null : res.video_id)
                                      }
                                      className="relative w-24 h-14 rounded-xl overflow-hidden shrink-0 border cursor-pointer group"
                                      style={{ borderColor: 'var(--border-subtle)' }}
                                    >
                                      <img src={thumbUrl} alt={res.title} className="w-full h-full object-cover" />
                                      <div className="absolute inset-0 bg-black/40 flex items-center justify-center group-hover:bg-black/20 transition">
                                        <Play className="w-4 h-4 text-white fill-current" />
                                      </div>
                                    </div>
                                  ) : (
                                    <div
                                      className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0"
                                      style={{
                                        backgroundColor: 'var(--bg-elevated)',
                                        color: isYoutube ? 'var(--accent-primary)' : 'var(--accent-secondary)',
                                      }}
                                    >
                                      {isYoutube ? <Youtube className="w-4 h-4" /> : <FileText className="w-4 h-4" />}
                                    </div>
                                  )}

                                  <div className="min-w-0 flex-1">
                                    <h4 className="font-semibold text-xs truncate">{res.title}</h4>
                                    <div
                                      className="flex flex-wrap items-center gap-2 text-[11px] mt-0.5"
                                      style={{ color: 'var(--text-secondary)' }}
                                    >
                                      <span className="font-medium">{res.channel || res.source || 'Official Docs'}</span>
                                      {res.views && <span>• {res.views}</span>}
                                      {res.duration && isYoutube && <span>• {res.duration}</span>}
                                    </div>
                                  </div>
                                </div>

                                <div className="flex items-center gap-1.5 shrink-0">
                                  {res.video_id && (
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setEmbeddedVideoId(embeddedVideoId === res.video_id ? null : res.video_id)
                                      }
                                      className="px-3 py-1.5 rounded-xl text-[11px] font-bold transition inline-flex items-center gap-1 cursor-pointer"
                                      style={{
                                        backgroundColor: 'var(--accent-primary)',
                                        color: 'var(--btn-text)',
                                      }}
                                    >
                                      <Play className="w-3 h-3 fill-current" />
                                      <span>{embeddedVideoId === res.video_id ? 'Hide' : 'Watch'}</span>
                                    </button>
                                  )}

                                  {res.url && (
                                    <a
                                      href={res.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold transition inline-flex items-center gap-1"
                                      style={{
                                        backgroundColor: 'var(--bg-elevated)',
                                        color: 'var(--text-primary)',
                                      }}
                                    >
                                      <span className="hidden sm:inline">{isYoutube ? 'YouTube' : 'Open'}</span>
                                      <ExternalLink className="w-3 h-3" />
                                    </a>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                      </div>
                    </div>
                  )}

                  {/* TAB 2: AI STUDY GUIDE */}
                  {lessonTab === 'guide' && (
                    <div
                      className="p-5 rounded-2xl border text-xs leading-relaxed"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    >
                      <MarkdownText
                        content={
                          currentDayObj.ai_generated_docs?.content ||
                          (currentDayObj.resources || []).find((r) => r.type === 'ai_generated_doc')?.content ||
                          `### ${currentDayObj.title}\n\n${currentDayObj.objective || ''}`
                        }
                      />
                    </div>
                  )}

                  {/* TAB 3: DAILY LAB & PERSONAL NOTES */}
                  {lessonTab === 'lab' && (
                    <div className="grid sm:grid-cols-2 gap-4">
                      {currentDayObj.practice_challenge && (
                        <div
                          className="p-4 rounded-2xl border flex flex-col justify-between"
                          style={{
                            backgroundColor: 'var(--accent-glow)',
                            borderColor: 'var(--border-subtle)',
                          }}
                        >
                          <div>
                            <div
                              className="flex items-center gap-1.5 text-[11px] font-bold uppercase mb-1.5"
                              style={{ color: 'var(--accent-primary)' }}
                            >
                              <Code2 className="w-3.5 h-3.5" />
                              <span>Hands-On Daily Lab</span>
                            </div>
                            <h4 className="font-bold text-sm font-display">{currentDayObj.practice_challenge.title}</h4>
                            <p className="text-xs mt-1.5 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                              {currentDayObj.practice_challenge.description}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => handleSendChat(`Show a short code solution for today's lab.`)}
                            className="mt-4 self-start px-3 py-1.5 rounded-xl text-xs font-bold cursor-pointer"
                            style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--accent-primary)' }}
                          >
                            Ask AI Tutor for Hint →
                          </button>
                        </div>
                      )}

                      <div
                        className="p-4 rounded-2xl border flex flex-col justify-between"
                        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                      >
                        <div className="flex items-center justify-between mb-2">
                          <label className="text-[11px] font-bold uppercase" style={{ color: 'var(--text-secondary)' }}>
                            Day {currentDayObj.day} Personal Notes
                          </label>
                          <button
                            type="button"
                            onClick={saveDayNote}
                            className="px-3 py-1 rounded-xl text-[11px] font-bold transition flex items-center gap-1 cursor-pointer"
                            style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }}
                          >
                            {noteSaved && <Check className="w-3 h-3" />}
                            <span>{noteSaved ? 'Saved' : 'Save Note'}</span>
                          </button>
                        </div>
                        <textarea
                          rows={5}
                          placeholder="Write your key takeaways or code snippets for today..."
                          value={noteDraft}
                          onChange={(e) => setNoteDraft(e.target.value)}
                          className="w-full p-3 rounded-xl border text-xs focus:outline-none"
                          style={{
                            backgroundColor: 'var(--bg-input)',
                            borderColor: 'var(--border-subtle)',
                            color: 'var(--text-primary)',
                          }}
                        />
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          </section>

          {/* RIGHT PANEL: COLLAPSIBLE AI TUTOR CHAT DOCK */}
          {tutorOpen && (
            <aside
              className="w-full lg:w-96 border-t lg:border-t-0 lg:border-l flex flex-col h-[500px] lg:h-[calc(100vh-4rem)] shrink-0"
              style={{ backgroundColor: 'var(--bg-base)', borderColor: 'var(--border-subtle)' }}
            >
              <div
                className="p-3.5 border-b flex items-center justify-between"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center gap-2">
                  <div
                    className="w-7 h-7 rounded-xl border flex items-center justify-center"
                    style={{
                      backgroundColor: 'var(--accent-glow)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--accent-primary)',
                    }}
                  >
                    <Cpu className="w-3.5 h-3.5" />
                  </div>
                  <div>
                    <div className="text-xs font-bold flex items-center gap-1.5 font-display">
                      <span>AI Tutor</span>
                      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--accent-success)' }} />
                    </div>
                    <div className="text-[10px] truncate max-w-[200px]" style={{ color: 'var(--text-secondary)' }}>
                      Day {currentDayObj.day} • {activeModule.skill} • {activeModelObj.label}
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setTutorOpen(false)}
                  title="Hide AI Tutor"
                  className="p-1.5 rounded-lg border transition cursor-pointer hover:opacity-80"
                  style={{
                    backgroundColor: 'var(--bg-elevated)',
                    borderColor: 'var(--border-subtle)',
                    color: 'var(--text-secondary)',
                  }}
                >
                  <PanelRightClose className="w-3.5 h-3.5" />
                </button>
              </div>

              {/* Quick Chips */}
              <div
                className="px-3.5 py-2 border-b flex items-center gap-1.5 overflow-x-auto"
                style={{ borderColor: 'var(--border-subtle)' }}
              >
                <button
                  type="button"
                  onClick={() =>
                    handleSendChat(
                      currentDayObj.ai_tutor_prompt ||
                        `Briefly explain Day ${currentDayObj.day} (${currentDayObj.title}) with a short code example.`
                    )
                  }
                  className="px-2.5 py-1 rounded-lg border text-[11px] font-semibold whitespace-nowrap cursor-pointer"
                  style={{
                    backgroundColor: 'var(--accent-glow)',
                    borderColor: 'var(--border-subtle)',
                    color: 'var(--accent-primary)',
                  }}
                >
                  ✨ Explain Day {currentDayObj.day}
                </button>
                <button
                  type="button"
                  onClick={() => handleSendChat(`Give me a quick 2-question quiz on Day ${currentDayObj.day}.`)}
                  className="px-2.5 py-1 rounded-lg text-[11px] font-medium whitespace-nowrap cursor-pointer"
                  style={{ backgroundColor: 'var(--bg-elevated)', color: 'var(--text-secondary)' }}
                >
                  🎯 Quiz me
                </button>
                <button
                  type="button"
                  onClick={() => handleSendChat(`Show a short code solution for today's task.`)}
                  className="px-2.5 py-1 rounded-lg text-[11px] font-medium whitespace-nowrap cursor-pointer"
                  style={{ backgroundColor: 'var(--bg-elevated)', color: 'var(--text-secondary)' }}
                >
                  💻 Task Hint
                </button>
              </div>

              {/* Messages */}
              <div className="flex-1 p-3.5 overflow-y-auto space-y-3">
                {(activeModule.chat_history || []).map((msg, idx) => {
                  const isUser = msg.role === 'user';
                  return (
                    <div key={idx} className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
                      <div
                        className="max-w-[88%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed border"
                        style={
                          isUser
                            ? {
                                backgroundColor: 'var(--accent-primary)',
                                borderColor: 'var(--accent-primary)',
                                color: 'var(--btn-text)',
                                fontWeight: 500,
                              }
                            : {
                                backgroundColor: 'var(--bg-surface)',
                                borderColor: 'var(--border-subtle)',
                                color: 'var(--text-primary)',
                              }
                        }
                      >
                        {isUser ? msg.content : <MarkdownText content={msg.content} />}
                      </div>
                    </div>
                  );
                })}

                {chatSending && (
                  <div className="flex justify-start">
                    <div
                      className="rounded-2xl px-3.5 py-2.5 border text-xs flex items-center gap-2"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-secondary)',
                      }}
                    >
                      <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: 'var(--accent-primary)' }} />
                      <span>Thinking...</span>
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>

              {/* Input */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendChat();
                }}
                className="p-3 border-t flex items-center gap-2"
                style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
              >
                <input
                  type="text"
                  placeholder="Ask AI Tutor..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  className="flex-1 px-3.5 py-2 rounded-xl border text-xs focus:outline-none"
                  style={{
                    backgroundColor: 'var(--bg-input)',
                    borderColor: 'var(--border-subtle)',
                    color: 'var(--text-primary)',
                  }}
                />
                <button
                  type="submit"
                  disabled={chatSending || !chatInput.trim()}
                  className="p-2 rounded-xl disabled:opacity-40 transition cursor-pointer"
                  style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--btn-text)' }}
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </aside>
          )}
        </div>
      )}
    </div>
  );
}
