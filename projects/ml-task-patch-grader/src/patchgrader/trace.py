import torch
from torch.overrides import TorchFunctionMode


class FirstNonFinite(TorchFunctionMode):
    """Remember the first torch op that turns finite inputs into a NaN or an infinity."""

    def __init__(self):
        super().__init__()
        self.found = ""

    def __torch_function__(self, func, types, args=(), kwargs=None):
        out = func(*args, **(kwargs or {}))
        if (
            not self.found
            and isinstance(out, torch.Tensor)
            and out.is_floating_point()
            and not torch.isfinite(out).all()
            and all(
                torch.isfinite(a).all()
                for a in args
                if isinstance(a, torch.Tensor) and a.is_floating_point()
            )
        ):
            kind = "NaN" if torch.isnan(out).any() else "infinity"
            self.found = f"{getattr(func, '__name__', 'op')} produced the first {kind}"
        return out
