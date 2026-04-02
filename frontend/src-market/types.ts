export interface AuthProfile {
  id: string;
  email: string;
  full_name?: string | null;
  avatar_url?: string | null;
  plan_tier?: string | null;
  stripe_customer_id?: string | null;
  subscription_status?: string | null;
}

export interface AuthContextValue {
  user: AuthProfile | null;
  loading: boolean;
  signInWithProvider: (provider: 'google' | 'github') => Promise<void>;
  signInWithMagicLink: (email: string) => Promise<void>;
  signOut: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  error?: string;
  message?: string;
}

export interface SimulationConfig {
  price: number;
  discount: number;
  days: number;
  agent_count: number;
  market_temperature: number;
  volatility: number;
  product_name: string;
  start_month?: number;
  mode?: 'skill_matched' | 'brutal';
  project_description?: string | null;
  project_budget?: number | string | null;
  competition_intensity?: number;
  price_elasticity_preset?: 'low' | 'calibrated' | 'high';
  budget_constraint_enabled?: boolean;
  traffic_channel_mix?: number;
}

export interface DailyMetric {
  day: number;
  buyers: number;
  waiting: number;
  leaving: number;
  revenue: number;
  gross_revenue?: number;
  refund_value?: number;
  conversion_rate: number;
  active_conversion_rate?: number;
  average_satisfaction: number;
  social_proof: number;
  missed_hits: number;
  active_agents?: number;
  exposed_agents?: number;
  returns?: number;
  cancellations?: number;
  dominant_channel?: string;
  season_name?: string;
  seasonal_multiplier?: number;
  channel_mix?: Record<string, number>;
  target_visibility_rate?: number;
  average_recommendation_boost?: number;
  competitor_purchases?: number;
  recommendation_lift?: number;
}

export interface RecommendedProduct {
  product_id: string;
  product_name: string;
  category: string;
  source_dataset: string;
  variant_tier?: string;
  brand_name?: string;
  effective_price: number;
  discount: number;
  score: number;
  shipping_days?: number;
  shipping_cost?: number;
  return_risk?: number;
  cancellation_risk?: number;
  popularity_score?: number;
  collaborative_score?: number;
  content_score?: number;
  review_score?: number;
  brand_trust_score?: number;
  seller_reputation?: number;
  shipping_score?: number;
  quality_score?: number;
  organic_discovery_score?: number;
}

export type CustomerType =
  | 'deal_hunter'
  | 'careful_planner'
  | 'essentials_guardian'
  | 'quality_seeker'
  | 'brand_loyalist'
  | 'convenience_buyer'
  | 'trend_chaser'
  | 'aspirational_buyer';

export interface AgentSnapshot {
  agent_id: string;
  customer_type: CustomerType;
  budget: number;
  satisfaction: number;
  patience: number;
  risk_aversion: number;
  deal_hunger: number;
  reference_price: number;
  active: boolean;
  owns_product: boolean;
  last_action: 'buy' | 'wait' | 'leave';
  buy_probability: number;
  memory_score: number;
  missed_hit_count: number;
  purchases: number;
  target_recommended?: boolean;
  recommendation_boost?: number;
  selected_product_name?: string | null;
  recommended_products?: RecommendedProduct[];
  decision_explanation?: DecisionExplanation | null;
}

export interface SimulationSummary {
  total_buyers: number;
  total_waiting: number;
  total_leaving: number;
  total_revenue: number;
  conversion_rate: number;
}

export interface ModelInfo {
  trained_at?: string;
  dataset_rows?: number;
  train_rows?: number;
  test_rows?: number;
  scenario_count?: number;
  buy_rate?: number;
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1?: number;
  roc_auc?: number;
  feedback_rows?: number;
  synthetic_rows?: number;
  retrain_count?: number;
  behavior_model_enabled?: boolean;
  real_dataset_rows?: number;
  real_customer_profiles?: number;
  real_data_sources?: string[];
  recommendation_engine_enabled?: boolean;
  recommendation_catalog_size?: number;
  recommendation_sources?: string[];
  recommendation_categories?: string[];
  recommendation_variant_tiers?: string[];
}

export interface MarketSummary {
  product_name: string;
  unique_buyers: number;
  market_hit_days: number;
  average_final_satisfaction: number;
  repeat_buyers: number;
  gross_revenue?: number;
  refund_value?: number;
  returns?: number;
  cancellations?: number;
  average_active_conversion_rate?: number;
  average_daily_active_agents?: number;
  average_daily_exposed_agents?: number;
  average_discovery_intensity?: number;
  product_durability?: number;
  dominant_season?: string;
  seasonal_run_peak?: number;
  trained_on_rows?: number;
  calibrated_demand_estimate?: number;
  behavior_sources?: string[];
  recommendation_engine_enabled?: boolean;
  recommendation_lift?: number;
  target_visibility_rate?: number;
  competitor_purchases?: number;
  channel_performance?: Array<{
    channel: string;
    impressions: number;
    purchases: number;
    conversion: number;
  }>;
  product_visibility?: Array<{
    product_id: string;
    product_name: string;
    category: string;
    source_dataset: string;
    variant_tier?: string;
    brand_name?: string;
    recommendations: number;
    visibility_rate?: number;
    effective_price?: number;
    shipping_days?: number;
    shipping_cost?: number;
    purchases?: number;
    quality_score?: number;
    organic_discovery_score?: number;
  }>;
  influencer_engine_enabled?: boolean;
  live_influencer_discovery_enabled?: boolean;
  influencer_data_sources?: string[];
  live_influencer_count?: number;
  instagram_influencer_count?: number;
  pricing_sheet_active?: boolean;
  pricing_entries_loaded?: number;
  campaign_memory_enabled?: boolean;
  campaign_memory_entries?: number;
  social_channel_share?: number;
  social_channel_conversion?: number;
  dominant_creator_audience?: string;
  projected_creator_visibility_lift?: number;
  projected_creator_conversion_lift?: number;
  top_influencers?: InfluencerSuggestion[];
}

export interface InfluencerSuggestion {
  influencer_id: string;
  name: string;
  handle: string;
  source: string;
  primary_platform: string;
  secondary_platform: string;
  niche: string;
  audience_focus: string;
  campaign_angle: string;
  fit_score: number;
  engagement_rate: number;
  estimated_reach_k: number;
  expected_visibility_lift: number;
  expected_conversion_lift: number;
  trust_score: number;
  audience_geography: string;
  audience_language: string;
  geography_alignment: number;
  audience_quality_score: number;
  authenticity_score: number;
  category_performance_score: number;
  historical_performance_score: number;
  brand_safety_score: number;
  content_style_fit: number;
  sponsorship_saturation: number;
  competitor_history_score: number;
  cross_platform_score: number;
  estimated_cost_per_post: number;
  pricing_currency: string;
  pricing_source: string;
  pricing_confidence: number;
  estimated_cac: number;
  estimated_roas: number;
  campaign_memory_score: number;
  campaign_memory_confidence: number;
  historical_campaign_count: number;
  reason_summary: string;
  rationale: string[];
  subscriber_count?: number | null;
  channel_url?: string | null;
  thumbnail_url?: string | null;
  recent_relevant_videos?: number;
}

export interface DecisionExplanation {
  previous_action?: 'buy' | 'wait' | 'leave' | null;
  changed_mind: boolean;
  change_score: number;
  reason_summary: string;
  explanation_lines: string[];
  market_price: number;
  discount: number;
  effective_price: number;
  affordability_ratio: number;
  reference_price: number;
  social_proof: number;
  scarcity_index: number;
  context_key: string;
  season_name?: string;
  seasonal_multiplier?: number;
  payday_effect?: number;
  festival_effect?: number;
  school_season_effect?: number;
  weather_effect?: number;
  buy_threshold: number;
  leave_threshold: number;
  noise: number;
  missed_hit_effect: number;
  population_effect: number;
  recent_experience_effect: number;
  satisfaction_effect: number;
  trend_effect: number;
  scarcity_effect: number;
  reference_effect: number;
  fit_bonus: number;
  price_penalty: number;
  cooldown_penalty: number;
  seasonality_effect?: number;
  target_recommended?: boolean;
  primary_channel?: string;
  recommendation_rank?: number | null;
  recommendation_boost?: number;
  competitor_pressure?: number;
  category_affinity_effect?: number;
  brand_loyalty_effect?: number;
  channel_effect?: number;
  trust_effect?: number;
  review_effect?: number;
  shipping_effect?: number;
  organic_discovery_effect?: number;
  switch_probability_hint?: number;
  target_brand_name?: string;
  target_shipping_days?: number;
  target_shipping_cost?: number;
  target_return_risk?: number;
  target_cancellation_risk?: number;
  target_score?: number;
  target_quality_score?: number;
  target_review_score?: number;
  target_brand_trust_score?: number;
  top_competitor_name?: string;
  top_competitor_brand_name?: string;
  top_competitor_shipping_days?: number;
  top_competitor_shipping_cost?: number;
  top_competitor_score?: number;
  top_competitor_quality_score?: number;
  top_competitor_review_score?: number;
  top_competitor_brand_trust_score?: number;
  selected_product_name?: string;
  recommended_products?: RecommendedProduct[];
}

export interface LearningSummary {
  appended_feedback_rows?: number;
  total_feedback_rows?: number;
  retrained?: boolean;
  retrain_count?: number;
  memory_updates?: number;
}

export interface RealismValidation {
  overall: 'PASS' | 'FAIL';
  tests: Array<{
    test: string;
    value: number | string | null;
    status: 'PASS' | 'FAIL' | 'SKIP';
    expected: string;
  }>;
}

export interface ModeAnalysis {
  mode_used: 'skill_matched' | 'brutal' | string;
  comparable_products: string[];
  success_probability: number;
  competition_level: string;
  insights: string[];
  extracted_category?: string;
  semantic_category?: string;
  target_segment?: string;
  budget_scale?: string;
  comparable_count?: number;
}

export interface CompetitorMistakeImpact {
  success_probability_delta: number;
  competition_effect: string;
  ranking_effect: string;
}

export interface CompetitorMistake {
  mistake: string;
  evidence: string[];
  impact: CompetitorMistakeImpact;
}

export interface CompetitorAnalysis {
  mode_used: 'competitor_mistake_analysis' | string;
  identified_mistakes: CompetitorMistake[];
  success_probability: {
    current: number;
    potential_after_fix: number;
  };
  competition_level: 'low' | 'medium' | 'high' | string;
  insights: {
    patterns: string[];
    opportunities: string[];
    warnings: string[];
  };
  recommended_actions: string[];
  confidence_score: number;
}

export interface CompetitorAssistantMessage {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  suggested_questions?: string[];
  created_at?: string;
}

export interface CompetitorAssistantMemory {
  focus_counts: Record<string, number>;
  preferred_topics: string[];
  remembered_notes: Array<{
    note: string;
    run_id?: string;
    product_name?: string;
    recorded_at?: string;
  }>;
  recent_products: Array<{
    run_id?: string;
    product_name?: string;
    recorded_at?: string;
  }>;
  updated_at?: string | null;
}

export interface CompetitorAssistantSession {
  run_id: string | null;
  product_name?: string | null;
  messages: CompetitorAssistantMessage[];
  memory_summary?: CompetitorAssistantMemory;
  updated_at?: string | null;
}

export interface SimulationResult {
  run_id: string;
  config: SimulationConfig;
  summary: SimulationSummary;
  daily_metrics: DailyMetric[];
  agent_snapshots: AgentSnapshot[];
  model_metrics: ModelInfo;
  market_summary: MarketSummary;
  learning_summary: LearningSummary;
  mode_analysis?: ModeAnalysis;
  competitor_analysis?: CompetitorAnalysis;
  realism_validation?: RealismValidation;
}

export interface RecentRun {
  id: string;
  product_name: string;
  summary: SimulationSummary;
  market_summary: Partial<MarketSummary>;
  created_at: string;
}
