"""Plot rho*u_x heatmaps at 7 x positions along the jet domain."""
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os

Ny, Nz = 288, 288
x_positions = [0, 1, 64, 128, 192, 254, 255]
labels = ['x=0 (inlet)', 'x=1', 'x=64', 'x=128', 'x=192', 'x=254 (nb)', 'x=255 (outlet)']

slices = {}
for xp in x_positions:
    path = f'slice_x{xp}.csv'
    df = pd.read_csv(path)
    # reshape flux_x into (Nz, Ny) with y=col, z=row
    flux = df['flux_x'].to_numpy().reshape(Nz, Ny)  # since z outer, y inner
    slices[xp] = flux

# Common color scale across all slices
vmin = min(s.min() for s in slices.values())
vmax = max(s.max() for s in slices.values())
print(f'global vmin={vmin:.4f} vmax={vmax:.4f}')
# Use symmetric scale centered at 0 so zero = neutral color
absmax = max(abs(vmin), abs(vmax))

# ---------- Figure 1: all 7 slices with symmetric coolwarm colormap ----------
fig, axes = plt.subplots(2, 4, figsize=(16, 8), constrained_layout=True)
axes = axes.flatten()
for i, xp in enumerate(x_positions):
    ax = axes[i]
    im = ax.imshow(slices[xp], origin='lower', cmap='coolwarm',
                   vmin=-absmax, vmax=absmax, aspect='equal')
    ax.set_title(labels[i], fontsize=11)
    ax.set_xlabel('y')
    ax.set_ylabel('z')
    # overlay orifice rectangle
    yi_lo, yi_hi = (Ny-45)//2, (Ny-45)//2 + 45
    zi_lo, zi_hi = (Nz-45)//2, (Nz-45)//2 + 45
    ax.add_patch(plt.Rectangle((yi_lo, zi_lo), 45, 45, fill=False, edgecolor='black', lw=0.5, ls='--'))
# hide last unused subplot
axes[-1].axis('off')
fig.colorbar(im, ax=axes[-1], label='flux_x = rho*u_x', fraction=0.5, aspect=20)
fig.suptitle('Jet flux (rho*u_x) at 7 x-positions — looking +x into the domain', fontsize=14)
plt.savefig('slice_heatmaps.png', dpi=150, bbox_inches='tight', facecolor='white')
print('Saved slice_heatmaps.png')

# ---------- Figure 2: inlet vs outlet side-by-side with SAME scale ----------
fig2, axes2 = plt.subplots(1, 3, figsize=(15, 5), constrained_layout=True)
for ax, xp, lbl in zip(axes2, [0, 254, 255], ['x=0 (inlet)', 'x=254 (interior neighbor)', 'x=255 (outlet TYPE_O cells)']):
    im = ax.imshow(slices[xp], origin='lower', cmap='coolwarm',
                   vmin=-absmax, vmax=absmax, aspect='equal')
    ax.set_title(lbl)
    ax.set_xlabel('y')
    ax.set_ylabel('z')
    yi_lo, yi_hi = (Ny-45)//2, (Ny-45)//2 + 45
    ax.add_patch(plt.Rectangle((yi_lo, (Nz-45)//2), 45, 45, fill=False, edgecolor='black', lw=0.8, ls='--'))
cbar = fig2.colorbar(im, ax=axes2, shrink=0.8, label='flux_x = rho*u_x')
fig2.suptitle('Inlet vs final interior cell vs outlet (TYPE_O)', fontsize=13)
plt.savefig('slice_compare.png', dpi=150, bbox_inches='tight', facecolor='white')
print('Saved slice_compare.png')

# Also print numerical summary
print('\n=== Per-slice statistics ===')
for xp in x_positions:
    s = slices[xp]
    in_orifice = s[(Ny-45)//2:(Ny-45)//2+45, (Nz-45)//2:(Nz-45)//2+45]
    out_orifice_mask = np.ones_like(s, dtype=bool)
    out_orifice_mask[(Ny-45)//2:(Ny-45)//2+45, (Nz-45)//2:(Nz-45)//2+45] = False
    out = s[out_orifice_mask]
    print(f'x={xp:>4}: total_sum={s.sum():>10.3f}  max={s.max():>7.4f}  in-orifice mean={in_orifice.mean():>7.4f}  outside-orifice mean={out.mean():>+8.5f}')
