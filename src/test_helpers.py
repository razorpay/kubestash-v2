"""Tests for the secret sync error handling in helpers.py.

Run from the src/ directory with the repository's dependencies installed:

    python -m unittest test_helpers -v

helpers.py loads the Kubernetes client configuration at import time, so the
in-cluster check is neutralised before the import; no cluster is contacted.
Every Kubernetes API call is mocked.
"""
import os
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import kubernetes.config

# Allow importing helpers outside a Kubernetes cluster.
kubernetes.config.load_incluster_config = lambda: None
kubernetes.config.load_kube_config = lambda *args, **kwargs: None

import helpers


def namespace_list_response(names):
  """Build an object shaped like the CoreV1Api().list_namespace() response."""
  return SimpleNamespace(
      items=[SimpleNamespace(metadata=SimpleNamespace(name=n)) for n in names])


class StatusFileTestCase(unittest.TestCase):
  """Base class giving each test its own ./prom/status working directory."""

  def setUp(self):
    self.old_cwd = os.getcwd()
    self.tmpdir = tempfile.mkdtemp()
    os.makedirs(os.path.join(self.tmpdir, 'prom'))
    os.chdir(self.tmpdir)

  def tearDown(self):
    os.chdir(self.old_cwd)
    shutil.rmtree(self.tmpdir, ignore_errors=True)

  def read_status(self):
    with open(os.path.join('prom', 'status')) as fp:
      return fp.read().strip()

  def write_status(self, code):
    helpers.statusFile(code)


class DescribeAllNsTests(StatusFileTestCase):

  def test_namespace_list_error_is_raised_not_swallowed(self):
    """A list_namespace failure must propagate, not return an empty list."""
    with mock.patch.object(helpers, 'kubernetes_core_api') as api:
      api.list_namespace.side_effect = helpers.ApiException(
          status=500, reason='Internal Server Error')
      with self.assertRaises(helpers.ApiException):
        helpers.describe_all_ns()


class SyncSecretFromDDBTests(StatusFileTestCase):

  def test_sync_fails_loudly_when_namespace_listing_fails(self):
    """A namespace-listing error must abort the sync as a failure.

    Before the fix the error was swallowed, an empty namespace list made the
    whole sync a no-op, and the sync still reported success.
    """
    ddb_data = {'ns1': {'secret1': {'KEY': 'dmFsdWU='}}}
    with mock.patch.object(helpers, 'get_credstash_data',
                           return_value=ddb_data), \
         mock.patch.object(helpers, 'kubernetes_core_api') as api, \
         mock.patch.object(helpers, 'addUpdateK8sSecret') as add_update:
      api.list_namespace.side_effect = helpers.ApiException(
          status=503, reason='Service Unavailable')
      with self.assertRaises(Exception):
        helpers.syncSecretFromDDB()
      add_update.assert_not_called()
      self.assertEqual(self.read_status(), 'Fail')

  def test_successful_sync_restores_healthy_status(self):
    """A fully successful sync must clear an earlier Fail status.

    Before the fix nothing ever wrote Healthy back, so one transient error
    left the controller marked unhealthy until the pod was restarted.
    """
    ddb_data = {'ns1': {'secret1': {'KEY': 'dmFsdWU='}}}
    self.write_status('Fail')
    with mock.patch.object(helpers, 'get_credstash_data',
                           return_value=ddb_data), \
         mock.patch.object(helpers, 'kubernetes_core_api') as api, \
         mock.patch.object(helpers, 'addUpdateK8sSecret',
                           return_value=0) as add_update:
      api.list_namespace.return_value = namespace_list_response(['ns1'])
      helpers.syncSecretFromDDB()
      add_update.assert_called_once_with(ddb_data)
      self.assertEqual(self.read_status(), 'Healthy')

  def test_sync_with_failed_secret_updates_keeps_fail_status(self):
    """A sync with per-secret update failures must stay marked as Fail."""
    ddb_data = {'ns1': {'secret1': {'KEY': 'dmFsdWU='}}}
    self.write_status('Fail')
    with mock.patch.object(helpers, 'get_credstash_data',
                           return_value=ddb_data), \
         mock.patch.object(helpers, 'kubernetes_core_api') as api, \
         mock.patch.object(helpers, 'addUpdateK8sSecret', return_value=1):
      api.list_namespace.return_value = namespace_list_response(['ns1'])
      helpers.syncSecretFromDDB()
      self.assertEqual(self.read_status(), 'Fail')


class AddUpdateK8sSecretTests(StatusFileTestCase):

  def test_failed_secret_updates_are_counted_and_reported(self):
    """addUpdateK8sSecret must report how many secrets failed to update."""
    with mock.patch.object(helpers, 'kubernetes_core_api') as api:
      api.read_namespaced_secret.side_effect = helpers.ApiException(
          status=404, reason='Not Found')
      api.create_namespaced_secret.side_effect = helpers.ApiException(
          status=403, reason='Forbidden')
      failed = helpers.addUpdateK8sSecret(
          {'ns1': {'secret1': {'KEY': 'dmFsdWU='}}})
      self.assertEqual(failed, 1)
      self.assertEqual(self.read_status(), 'Fail')

  def test_successful_secret_updates_are_counted_as_zero(self):
    """A fully applied update run reports zero failures."""
    existing = SimpleNamespace(data={'OTHER': 'eHk='}, type='Opaque')
    with mock.patch.object(helpers, 'kubernetes_core_api') as api:
      api.read_namespaced_secret.return_value = existing
      failed = helpers.addUpdateK8sSecret(
          {'ns1': {'secret1': {'KEY': 'dmFsdWU='}}})
      self.assertEqual(failed, 0)


if __name__ == '__main__':
  unittest.main()
