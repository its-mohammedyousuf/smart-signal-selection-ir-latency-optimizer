import { BookOpenText, CircleHelp, FlaskConical, ShieldCheck } from "lucide-react";

const references = [
  {
    authors: "Dash & Dash (2016)",
    title: "A Hybrid Stock Trading Framework Integrating Technical Analysis with Machine Learning Techniques",
    doi: "10.1016/j.jfds.2016.03.002",
  },
  {
    authors: "Ayala et al. (2021)",
    title: "Technical Analysis Strategy Optimization Using a Machine Learning Approach in Stock Market Indices",
    doi: "10.1016/j.knosys.2021.107119",
  },
  {
    authors: "Deng et al. (2017)",
    title: "Deep Direct Reinforcement Learning for Financial Signal Representation and Trading",
    doi: "10.1109/TNNLS.2016.2522401",
  },
  {
    authors: "Kwak et al. (2023)",
    title: "Self-Attention Based Deep Direct Recurrent Reinforcement Learning with Hybrid Loss for Trading Signal Generation",
    doi: "10.1016/j.ins.2022.12.042",
  },
];

export default function ResearchPage() {
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">PROJECT METHODOLOGY</p>
          <h1 className="page-title">A transparent decision-support workflow.</h1>
          <p className="page-subtitle">
            The platform compares signal quality with a simple, explicit model of execution friction.
          </p>
        </div>
      </div>

      <div className="dataset-notice">
        <ShieldCheck size={15} />
        <span>
          <strong>Research simulator, not an execution system.</strong> It does not submit orders,
          provide investment advice, or use live exchange connectivity.
        </span>
      </div>

      <section className="research-grid">
        <article className="panel">
          <div className="panel-heading"><h2 className="panel-title">Project objective</h2><FlaskConical size={17} color="#6a8cc3" /></div>
          <p className="research-copy">
            Predictive signals can lose value when they are delayed or costly to trade. This project
            evaluates and selects signals on historical training observations, then measures
            performance on a later held-out interval while applying configurable delay and turnover
            costs.
          </p>
          <div className="formula">Maximise held-out annualised Information Ratio under execution constraints</div>
          <p className="research-copy">
            Information Ratio is calculated from portfolio returns relative to the sample benchmark.
            When the unconstrained baseline IR is non-positive or undefined, retention is reported as
            unavailable rather than a misleading percentage.
          </p>
        </article>

        <article className="panel">
          <div className="panel-heading"><h2 className="panel-title">Current simulation boundaries</h2><CircleHelp size={17} color="#6a8cc3" /></div>
          <ul className="reference-list">
            <li>Signals are ranked by training-window mean cross-sectional IC.</li>
            <li>The active dataset is split chronologically: first 70% for selection, later 30% for reporting.</li>
            <li>Latency is an integer number of dataset bars; it does not represent millisecond execution.</li>
            <li>Transaction costs are basis points charged on one-way portfolio turnover; the first allocation is measured from cash.</li>
            <li>Capital limits, exchange throughput, market impact, and live execution are not modeled yet.</li>
            <li>The built-in choices are a cited 2011 UCI Dow Jones weekly dataset and a deterministic synthetic daily panel.</li>
            <li>OHLCV uploads derive momentum, trend, reversal, and next-observation returns from close prices; sentiment is not fabricated.</li>
            <li>Public demo uploads are shared and may be lost on a free-host restart; only upload data you can redistribute.</li>
          </ul>
        </article>

        <article className="panel">
          <div className="panel-heading"><h2 className="panel-title">Signal quality metrics</h2><BookOpenText size={17} color="#6a8cc3" /></div>
          <div className="formula">IC(t) = corr across assets(signal(t), forward return(t))<br />ICIR = mean(IC) / std(IC)<br />Portfolio IR = mean(active return) / std(active return) × √periods-per-year</div>
          <p className="research-copy">
            IC and Rank IC evaluate cross-sectional ordering. ICIR summarizes consistency through
            time; portfolio IR is a separate return-based measure. Annualized portfolio metrics use
            the active dataset cadence (252 daily or 52 weekly periods per year for the included samples).
          </p>
        </article>

        <article className="panel">
          <div className="panel-heading"><h2 className="panel-title">Literature starting points</h2><BookOpenText size={17} color="#6a8cc3" /></div>
          <ol className="reference-list">
            {references.map((reference) => (
              <li key={reference.doi}>
                <strong>{reference.authors}.</strong> {reference.title}.{" "}
                <a href={`https://doi.org/${reference.doi}`} rel="noreferrer" target="_blank">
                  DOI: {reference.doi}
                </a>
              </li>
            ))}
          </ol>
        </article>
      </section>
    </>
  );
}
