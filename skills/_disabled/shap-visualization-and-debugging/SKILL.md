---
name: shap-visualization-and-debugging
description: "Expertise in generating, correctly formatting, and debugging SHAP values and visualizations for machine learning models (including handling multi-class outputs, bar, summary, scatter, and force plots)."
---

# SHAP Visualization & Debugging Guide

This skill addresses common pitfalls and outlines best practices for generating SHAP values and rendering SHAP plots correctly.

## 1. Extracting the Correct Target Class (Multi-class & Binary)
A frequent issue when passing SHAP values to visualization functions (e.g., `shap.plots.bar`, `shap.plots.scatter`) is a mismatch in matrix dimensions, especially when the explainer returns multi-class arrays.
- **Problem**: `TreeExplainer` on Random Forest/XGBoost often returns a list or a 3D array `(n_samples, n_features, n_classes)`. Passing this directly to `shap.plots.scatter` or `shap.plots.beeswarm` crashes.
- **Solution**: Always extract the positive class (or the specific class of interest).
```python
# If SHAP returns a list of Explanations (one per class)
if isinstance(sv, list):
    sv = sv[1]

# If SHAP returns a 3D Explanation tensor
if len(sv.shape) == 3:
    sv = sv[:, :, 1] # Extract class 1
```

## 2. Visualization Functions & Parameters
### Bar & Summary (Beeswarm) Plots
- **Adding more columns**: By default, SHAP shows 10 features. Use `max_display` to increase this.
- **Example**: `shap.plots.beeswarm(sv, max_display=20, show=False)`

### Scatter Plots
- **Feature Selection**: Scatter plots require passing a 1D slice of the Explanation object.
- **Example**: `shap.plots.scatter(sv[:, "feature_name"], color=sv[:, "other_feature"], show=False)`

### Force Plots (Local Explanation)
- **Matplotlib rendering**: In notebooks or Gradio, HTML/JS might not render properly. Force Matplotlib rendering for static outputs.
- **Example**: `shap.plots.force(sv[patient_index], matplotlib=True, show=False)`

## 3. Matplotlib & Gradio Integration (The "Blank Plot" Pitfall)
When wrapping SHAP inside a web framework (like Gradio or Flask) or generating images for a poster, a very common bug is getting a **blank plot** for `scatter` or `force` plots.
- **Root Cause**: `shap.plots.scatter` and `shap.plots.force(..., matplotlib=True)` create their own *new* figures internally. If you create an empty figure upfront (`fig = plt.figure()`) and return it, you will return a blank canvas while SHAP draws on a newly spawned figure.
- **Solution**: Never pre-create the figure for these plots. Instead, call the plotting function, then use `plt.gcf()` to grab whichever figure SHAP actually drew on!

**Best Practice Pattern:**
```python
plt.close('all')

if plot_type == "Summary":
    plt.figure(figsize=(10, 7)) # Safe to pre-create for bar/beeswarm
    shap.plots.beeswarm(sv, show=False)
elif plot_type == "Scatter":
    # DO NOT pre-create figure. Let SHAP create it.
    shap.plots.scatter(sv[:, feat_idx], color=sv[:, other_idx], show=False)
elif plot_type == "Force":
    # Adjust figsize directly in the force plot arguments
    shap.plots.force(sv[0], matplotlib=True, figsize=(14, 4), show=False)

fig = plt.gcf() # Grab the active figure!
```
- Wrap the plotting logic in a `try-except` block to gracefully return the error message as an image if a specific feature slice fails.

## 4. Multi-Sample Interactive Force Plots (JS rendering in Gradio)
`shap.plots.force` with multiple samples generates an interactive Javascript visualization. This cannot be rendered using Matplotlib (`matplotlib=True` only supports single samples). In Gradio, `gr.Plot` only supports Matplotlib/Plotly/Altair figures, so the JS bundle must be injected into a `gr.HTML` component using an `iframe` (because Gradio strips inline scripts from raw HTML components).

**Implementation Pattern:**
`python
import html as _html

def force_multi(sv, start, n):
    # Extract subset of samples
    fp = shap.plots.force(sv[start:start + n])
    
    # Bundle SHAP JS and HTML payload
    doc = f"<head>{shap.getjs()}</head><body>{fp.html()}</body>"
    
    # Wrap in iframe for Gradio isolation
    return f'<iframe srcdoc="{_html.escape(doc, quote=True)}" width="100%" height="450" frameborder="0"></iframe>'

# In Gradio UI
# html_output = gr.HTML()
`
- **Fallback for older SHAP API**: If `shap.plots.force` crashes on multi-sample Explanation objects, use the legacy call: `shap.force_plot(sv.base_values[0], sv.values[start:start+n], data_features.iloc[start:start+n])`
- **Performance warning**: Do not render thousands of samples at once, as the JS payload scales linearly with samples and will lag the browser. (Recommended `n <= 300`).
