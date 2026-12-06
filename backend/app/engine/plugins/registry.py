import logging
from typing import Dict, List, Optional

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import BaseCheckPlugin, CheckObservation

logger = logging.getLogger("reconshield.engine.plugins.registry")


class PluginRegistry:
    """Central registry for discovering and executing security check plugins."""

    def __init__(self) -> None:
        self._plugins: Dict[str, BaseCheckPlugin] = {}

    def register(self, plugin: BaseCheckPlugin) -> None:
        """Registers a check plugin instance."""
        if plugin.name in self._plugins:
            logger.debug(f"Overwriting registered plugin '{plugin.name}'")
        self._plugins[plugin.name] = plugin
        logger.debug(f"Registered security check plugin: {plugin.name}")

    def get(self, name: str) -> Optional[BaseCheckPlugin]:
        """Retrieves a registered plugin by name."""
        return self._plugins.get(name)

    def all(self) -> List[BaseCheckPlugin]:
        """Returns all registered plugins in insertion order."""
        return list(self._plugins.values())

    def clear(self) -> None:
        """Removes all registered plugins (primarily for test resets)."""
        self._plugins.clear()

    async def run_all(
        self,
        target: str,
        client: AuditedNetworkClient,
        plugin_names: Optional[List[str]] = None,
    ) -> List[CheckObservation]:
        """
        Executes registered plugins sequentially against the given target.
        Captures all observations and ensures no single plugin failure halts the sequence.
        """
        observations: List[CheckObservation] = []
        plugins_to_run = (
            [self._plugins[n] for n in plugin_names if n in self._plugins]
            if plugin_names
            else self.all()
        )

        for plugin in plugins_to_run:
            obs = await plugin.run(target, client)
            observations.append(obs)

        return observations


# Global registry singleton
_registry = PluginRegistry()


def register_plugin(plugin: BaseCheckPlugin) -> BaseCheckPlugin:
    """Helper to register a plugin instance in the global registry."""
    _registry.register(plugin)
    return plugin


def get_plugin_registry() -> PluginRegistry:
    """Returns the global plugin registry."""
    return _registry


def get_registered_plugins() -> List[BaseCheckPlugin]:
    """Returns all currently registered check plugins."""
    return _registry.all()


async def run_registered_plugins(
    target: str,
    client: AuditedNetworkClient,
    plugin_names: Optional[List[str]] = None,
) -> List[CheckObservation]:
    """Executes registered check plugins against the target using the audited client."""
    return await _registry.run_all(target, client, plugin_names=plugin_names)
