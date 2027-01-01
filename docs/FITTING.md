# Private fit-source audit

Run this after changing the local normalized fit or the C1 fit formulas:

```powershell
build/engineering/venv/Scripts/python.exe cad/suit/fit_sources.py
```

It reads `private/mark46-fit.json`, the local upright scan selected by the fit code, the measurement form, and current C1 fit/shape formulas. It writes `private/Workshop/Fit-sources.pdf` and `private/Workshop/Fit-sources.json`. Both outputs are local and ignored. The normalized measurement file and its notes are not changed; personal notes are not copied into the audit.

The report separates tape/straight-span values from scan proxies and explicit CAD allowances. It shows same-level section comparisons, loop-to-ellipse back-calculations, and the scan-axis adjustment used to match the arm segment tape sum. These comparisons do not grant a fit pass. A negative perimeter residual means the scan/ellipse proxy is shorter than the corresponding loop tape; a shape conflict needs landmark and physical mock-up review.

Treat `HOLD` as a stop for missing/invalid inputs or missing scan. `REVIEW REQUIRED` means the input schema is readable but the report found checks that need human review. Fields marked check-only or not used by the current solids remain in the private inventory so they are not mistaken for applied CAD dimensions. In particular, different barefoot and shoe-on ankle baselines require a same-baseline check before accepting the shin termination.

The code and this document contain no completed fitting values. Keep the generated audit private and separate from blank templates.
