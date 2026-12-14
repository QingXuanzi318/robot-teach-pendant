import pytest
from backend.adapters.base_adapter import BaseAdapter
def test_abstract():
    with pytest.raises(TypeError): BaseAdapter()
import inspect
from typing import get_type_hints
from backend.adapters.base_adapter import BaseAdapter

def test_exact_interface_and_annotations():
    expected={'connect','disconnect','is_connected','get_state','set_axis','set_all_axes','set_speed','get_tcp_pose','home'}
    assert BaseAdapter.__abstractmethods__==expected
    for name in expected:
        method=getattr(BaseAdapter,name)
        hints=get_type_hints(method)
        assert 'return' in hints and method.__doc__
        for parameter in inspect.signature(method).parameters:
            if parameter!='self':assert parameter in hints
