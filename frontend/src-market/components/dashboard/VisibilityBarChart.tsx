import { motion } from 'framer-motion';
import type { MarketSummary } from '@/types';
import { formatCurrency } from '@/utils/format';

type VisibilityBarChartProps = {
  products: NonNullable<MarketSummary['product_visibility']>;
};

export const VisibilityBarChart = ({ products }: VisibilityBarChartProps) => {
  if (!products.length) {
    return (
      <div className="glass-panel rounded-[2rem] p-6">
        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Discovery spread</p>
        <h3 className="mt-3 text-2xl font-semibold text-white">Product visibility arena</h3>
        <div className="mt-8 grid h-72 place-items-center rounded-[1.6rem] border border-dashed border-white/12 bg-black/20 text-sm text-white/45">
          Product visibility appears after a simulation run.
        </div>
      </div>
    );
  }

  const topProducts = products.slice(0, 6);
  const maxRecommendations = Math.max(...topProducts.map((product) => product.recommendations), 1);

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Discovery spread</p>
          <h3 className="mt-3 text-2xl font-semibold text-white">Product visibility arena</h3>
          <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">
            This shows which products won recommendation slots and how much of that attention turned into purchases.
          </p>
        </div>
        <div className="rounded-[1.4rem] border border-white/10 bg-black/25 px-4 py-4 text-right">
          <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/38">Tracked products</p>
          <p className="mt-3 text-3xl font-semibold text-white">{products.length}</p>
        </div>
      </div>

      <div className="mt-8 grid gap-4">
        {topProducts.map((product) => {
          const width = `${(product.recommendations / maxRecommendations) * 100}%`;
          const purchaseRate =
            product.recommendations > 0 ? ((product.purchases ?? 0) / product.recommendations) * 100 : 0;
          return (
            <div key={product.product_id} className="rounded-[1.6rem] border border-white/8 bg-black/20 p-4">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <p className="text-sm font-medium text-white">{product.product_name}</p>
                  <p className="mt-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/36">
                    {product.category} / {product.source_dataset}
                    {product.variant_tier ? ` / ${product.variant_tier}` : ''}
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-4 text-sm text-white/58 lg:min-w-[22rem] lg:text-right">
                  <div>
                    <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/34">Recommendations</p>
                    <p className="mt-1 text-white">{product.recommendations}</p>
                  </div>
                  <div>
                    <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/34">Purchases</p>
                    <p className="mt-1 text-white">{product.purchases ?? 0}</p>
                  </div>
                  <div>
                    <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/34">Price</p>
                    <p className="mt-1 text-white">
                      {typeof product.effective_price === 'number' ? formatCurrency(product.effective_price) : '--'}
                    </p>
                  </div>
                </div>
              </div>

              <div className="mt-4 h-3 overflow-hidden rounded-full bg-white/8">
                <motion.div
                  className="h-full rounded-full bg-[linear-gradient(90deg,rgba(255,255,255,0.95),rgba(83,255,182,0.86))]"
                  style={{ width }}
                  initial={{ width: 0 }}
                  animate={{ width }}
                  transition={{ duration: 0.8, ease: 'easeOut' }}
                />
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs uppercase tracking-[0.18em] text-white/42">
                <span>Visibility rate {typeof product.visibility_rate === 'number' ? `${(product.visibility_rate * 100).toFixed(1)}%` : '--'}</span>
                <span>Purchase capture {purchaseRate.toFixed(1)}%</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
