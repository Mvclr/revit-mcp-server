# -*- coding: UTF-8 -*-
"""
Status Module for Revit MCP
Handles API status and health check endpoints
"""

from pyrevit import routes
import logging
from utils import make_error, make_success

logger = logging.getLogger(__name__)

def register_status_routes(api):
    """Register all status-related routes with the API"""

    @api.route("/get_revit_status/", methods=["GET"])
    @api.route('/status/', methods=["GET"])
    def revit_status():
        """
        Health check endpoint that verifies Revit context availability

        Returns:
            dict: Health status with Revit document information
        """
        try:
            from pyrevit import revit

            doc = revit.doc
            if doc:
                return make_success(
                    data={
                        "item": {
                            "status": "active",
                            "health": "healthy",
                            "revit_available": True,
                            "document": {
                                "title": doc.Title if doc.Title else "Untitled",
                                "path": getattr(doc, "PathName", ""),
                                "is_workshared": getattr(doc, "IsWorkshared", False),
                            },
                            "api_name": "revit_mcp",
                        }
                    },
                    message="Revit is active and healthy.",
                    metadata={"endpoint": "get_revit_status"},
                )
            else:
                return make_error(
                    "No active Revit document is available.",
                    code="no_active_document",
                    details={"revit_available": False, "api_name": "revit_mcp"},
                    metadata={"endpoint": "get_revit_status"},
                    recoverable=True,
                    http_status=503,
                )

        except Exception as e:
            logger.error("Health check failed:{}".format(str(e)))
            return make_error(
                "Failed to check Revit status.",
                code="status_check_failed",
                details={"exception": str(e), "api_name": "revit_mcp"},
                metadata={"endpoint": "get_revit_status"},
                recoverable=True,
                http_status=503,
            )

    logger.info("Status routes registered successfully")
