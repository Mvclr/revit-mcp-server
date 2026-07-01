# -*- coding: utf-8 -*-
"""Tool registration system for Revit MCP Server."""


ALL_TOOLS = {
    "ai_element_filter",
    "analyze_model_statistics",
    "check_clashes",
    "clear_colors",
    "color_splash",
    "create_detail_line",
    "create_dimensions",
    "create_duct",
    "create_grid",
    "create_level",
    "create_line_based_element",
    "create_mep_system",
    "create_pipe",
    "create_room",
    "create_room_separation",
    "create_schedule",
    "create_sheet",
    "create_structural_framing",
    "create_surface_based_element",
    "create_view",
    "delete_elements",
    "execute_revit_code",
    "export_document",
    "export_ifc",
    "export_room_data",
    "get_current_view_elements",
    "get_current_view_info",
    "get_element_properties",
    "get_material_quantities",
    "get_revit_model_info",
    "get_revit_status",
    "get_revit_view",
    "get_selected_elements",
    "link_file",
    "list_category_parameters",
    "list_families",
    "list_family_categories",
    "list_levels",
    "list_revit_views",
    "load_family",
    "modify_element",
    "place_family",
    "save_document",
    "set_active_view",
    "set_parameter",
    "tag_elements",
    "tag_walls",
    "transform_elements",
}

READ_ONLY_TOOLS = {
    "ai_element_filter",
    "analyze_model_statistics",
    "check_clashes",
    "export_room_data",
    "get_current_view_elements",
    "get_current_view_info",
    "get_element_properties",
    "get_material_quantities",
    "get_revit_model_info",
    "get_revit_status",
    "get_revit_view",
    "get_selected_elements",
    "list_category_parameters",
    "list_families",
    "list_family_categories",
    "list_levels",
    "list_revit_views",
}

GPT_SAFE_TOOLS = READ_ONLY_TOOLS | {
    "export_document",
    "export_ifc",
}

TOOL_PROFILES = {
    "full": ALL_TOOLS,
    "gpt-safe": GPT_SAFE_TOOLS,
    "read_only": READ_ONLY_TOOLS,
}


class ProfiledMCP:
    """Proxy FastMCP registration so profile-disabled tools are not exposed."""

    def __init__(self, mcp, allowed_tools):
        self._mcp = mcp
        self.allowed_tools = set(allowed_tools)
        self.registered_tools = set()
        self.skipped_tools = set()

    def tool(self, *args, **kwargs):
        real_decorator = self._mcp.tool(*args, **kwargs)

        def decorator(func):
            if func.__name__ not in self.allowed_tools:
                self.skipped_tools.add(func.__name__)
                return func
            self.registered_tools.add(func.__name__)
            return real_decorator(func)

        return decorator


def allowed_tools_for_profile(profile):
    """Return the tool names exposed by a profile."""
    if profile not in TOOL_PROFILES:
        raise ValueError("Unknown tool profile: {}".format(profile))
    return set(TOOL_PROFILES[profile])


def register_tools(
    mcp_server,
    revit_get_func,
    revit_post_func,
    revit_image_func,
    profile="full",
):
    """Register all tools with the MCP server"""
    profiled_mcp = ProfiledMCP(mcp_server, allowed_tools_for_profile(profile))

    # Import all tool modules
    from .status_tools import register_status_tools
    from .view_tools import register_view_tools
    from .family_tools import register_family_tools
    from .model_tools import register_model_tools
    from .colors_tools import register_colors_tools
    from .code_execution_tools import register_code_execution_tools
    from .building_tools import register_building_tools
    from .editing_tools import register_editing_tools
    from .structure_tools import register_structure_tools
    from .annotation_tools import register_annotation_tools
    from .analysis_tools import register_analysis_tools
    from .documentation_tools import register_documentation_tools
    from .room_tools import register_room_tools
    from .view_management_tools import register_view_management_tools
    from .tag_tools import register_tag_tools
    from .transform_tools import register_transform_tools
    from .mep_tools import register_mep_tools
    from .parameter_tools import register_parameter_tools
    from .interop_tools import register_interop_tools
    from .detail_tools import register_detail_tools
    from .clash_tools import register_clash_tools
    from .document_tools import register_document_tools

    # Register tools from each module
    register_status_tools(profiled_mcp, revit_get_func)
    register_view_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_family_tools(profiled_mcp, revit_get_func, revit_post_func)
    register_model_tools(profiled_mcp, revit_get_func)
    register_colors_tools(profiled_mcp, revit_get_func, revit_post_func)
    register_code_execution_tools(
        profiled_mcp, revit_get_func, revit_post_func, revit_image_func
    )
    register_building_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_editing_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_structure_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_annotation_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_analysis_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_documentation_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_room_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_view_management_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_tag_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_transform_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_mep_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_parameter_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_interop_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_detail_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_clash_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    register_document_tools(profiled_mcp, revit_get_func, revit_post_func, revit_image_func)
    return profiled_mcp
