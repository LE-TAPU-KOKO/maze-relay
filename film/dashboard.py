"""Reconstruct the cited Flagsmith 2.295.2 screens from preserved state."""
from html import escape

def chrome(active):
    labels = ["Features", "Experiments", "Metrics", "Scheduling", "Feature Change Requests",
              "Identities", "SDK Keys", "Environment Settings"]
    icons = ["◉", "♟", "▥", "◔", "♧", "♙", "‹›", "⚙"]
    return ('''<div class="flag-chrome"><span class="flag-logo" aria-label="Flagsmith"></span><b>Local ML Rollouts</b>
      <span>⌃</span><span>/</span><b>Maze Rollout Lab</b><span class="flag-push"></span>
      <span>Getting Started</span><span>Docs</span><span>Account</span></div>
      <div class="flag-tabs"><b>Environments</b><span>Segments</span><span>Lifecycle</span><span>Audit Log</span>
      <span>Segment Change Requests</span><span>Integrations</span><span>Compare</span></div>
      <div class="flag-nav"><div class="flag-select">Development <span>⌄</span></div>'''+
      ''.join(f'<div class="{"selected" if name==active else ""}"><i>{icon}</i>{name}</div>'
              for icon,name in zip(icons,labels))+'<small>2.295.2</small></div>')

def capture(inner, active="Experiments", classes=""):
    return f'<div class="flag-ui {classes}">{chrome(active)}<div class="flag-main">{inner}</div></div>'

def experiment_header(status):
    return (f'<div class="flag-form-top"><strong>A/B · Maze release</strong>'
            f'<span class="flag-state {"flag-done" if status=="Completed" else ""}">• {status}</span></div>'
            '<p><b>maze_verified_in_budget</b><span class="flag-muted"> · started 29 Nov 2026</span></p>')

def setup():
    return capture(experiment_header("Draft")+
      '''<div class="flag-hypothesis"><b>Hypothesis</b><br>Weight-written inference improves timely verified solves by at least five percentage points.</div>
      <div class="flag-config"><div><span>Feature flag</span><b class="flag-code">solver_route</b></div>
      <div><span>Primary Metric</span><b>maze_verified_in_budget</b><small>↑ should increase</small></div>
      <div><span>Rollout configuration</span><b>Registered participants</b>
      <div class="flag-weight"><span>Eligible traffic</span><strong id="flag-draft-weight">0%</strong></div>
      <div class="flag-weight"><span><i class="fs-dot control"></i>Control</span><strong>50%</strong></div>
      <div class="flag-weight"><span><i class="fs-dot candidate"></i>weight_written</span><strong>50%</strong></div></div></div>
      <div class="flag-annotation">Recorded experiment setup · 0% before launch · keyed variant <code>weight_written</code></div>''',
      classes="flag-setup")

def analysis(ab, inference):
    point, low, high = (inference[key]*100 for key in ("lift", "ci_low", "ci_high"))
    width = 50
    pct = lambda x: 100 * (x+15)/width
    rows = []
    for i, arm in enumerate(ab["arms"]):
        control = i == 0
        rows.append(f'''<tr><td><i class="fs-dot {"control" if control else "candidate"}"></i>{"Control" if control else "weight_written"}</td>
          <td>{arm["exposures"]}</td><td>{arm["conversions"]/arm["exposures"]:.1%}</td>
          <td>{"Baseline" if control else f"+{point:.1f}%"}</td><td>{"Baseline" if control else f"[{low:.1f}%, {high:.1f}%]"}</td>
          <td><i class="prob-line {"weak" if control else ""}"></i>{"&lt; 1%" if control else "&gt; 99%"}</td></tr>''')
    marks=''.join(f'<i style="left:{pct(x)}%"><span>{x}%</span></i>' for x in (-10,0,10,20,30))
    return capture(f'''<h3>Analysis</h3><div class="flag-plot-card"><div><span class="flag-primary">Primary</span> <b>maze_verified_in_budget</b></div>
      <div class="flag-plot">{marks}<span class="plot-control" style="left:{pct(0)}%"><i class="fs-dot control"></i>Control</span>
      <span class="plot-variant" style="left:{pct(low)-15}%"><i class="fs-dot candidate"></i>weight_written</span>
      <div class="fs-interval" style="left:{pct(low)}%;width:{pct(high)-pct(low)}%"></div>
      <div class="fs-estimate" style="left:{pct(point)}%"><strong>+{point:.1f}%</strong><i></i></div></div></div>
      <table class="flag-table"><thead><tr><th>VARIANT</th><th>EXPOSURES</th><th>OCC. RATE</th><th>DELTA</th><th>CREDIBLE INTERVAL (95%)</th><th>WIN PROBABILITY</th></tr></thead>
      <tbody>{"".join(rows)}</tbody></table><div class="flag-annotation">Native Flagsmith scorecard · tool probability &gt; 99.99% · 800 reconciled identities</div>''',
      classes="flag-analysis")

def release(ab, digest, boot):
    return capture(experiment_header("Completed")+
      f'''<div class="flag-winner"><b>✓ &gt; 99% Winner Probability Confirmed</b><br>
      <i class="fs-dot candidate"></i><b>weight_written</b> is outperforming <i class="fs-dot control"></i><b>Control</b>
      by +{100*ab["native_lift"]:.1f}% with &gt; 99% probability of being the best variant.</div>
      <div class="flag-config"><div><span>Feature flag</span><b class="flag-code">solver_route</b></div>
      <div><span>Primary Metric</span><b>maze_verified_in_budget</b></div><div><span>Rollout configuration</span>
      <b><i class="fs-dot candidate"></i>weight_written rolled out to everyone.</b></div></div>
      <div class="flag-receipts"><div><small>Before · Control</small><b>Sapient HRM</b></div>
      <div><small>Human-approved digest</small><b>{escape(digest)}</b></div>
      <div><small>After · Standard</small><b>LoopedWSP</b></div></div>
      <div class="flag-annotation flag-boot">Serving receipts · same participant · same maze · same boot {escape(boot)}</div>''',
      classes="flag-release")

def segment(standard, strict):
    paths=''.join(f'<div class="flag-feature">{name}</div>' for name in
        ('calibration_route', 'race_access', 'solver_emergency_stop', 'solver_route', 'solver_safe_mode'))
    overlay='''<div class="flag-scrim"></div><div class="flag-drawer"><header>Edit Feature: solver_route <span>×</span></header>
       <nav><span>Value</span><b>Segment Overrides</b><span>Dependencies</span><span>Identity Overrides</span><span>Usage</span></nav>
       <h3>Segment Overrides</h3><p>Segment Overrides apply when the identity traits match the segment rules.</p>
       <div class="flag-override"><strong>◔ Strict latency · under 1500 ms</strong><div class="flag-override-body">
       <div><span>Enabled</span><i class="flag-toggle"></i></div><div><span>Segment Control Value <small>100%</small></span>
       <strong class="flag-form-value">hrm</strong></div></div>
       <div class="flag-weight"><b>weight_written · wsp</b><span>Override Weight <b>0%</b></span></div></div></div>'''
    results=f'''<div class="flag-sla-reads"><b>Verified request readbacks</b><div>
       <span>20 s · LoopedWSP <b>{standard["ms"]:,.0f} ms</b></span><span>1.25 s · Sapient HRM <b>{strict["ms"]:,.0f} ms</b></span></div></div>'''
    return (f'<div class="flag-ui flag-segment">{chrome("Features")}'
       f'<div class="flag-main"><h3>Features</h3>{paths}</div>{overlay}{results}</div>')
