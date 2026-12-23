# Отдельный загрузочный Cinder Volume.
# Он создаётся на основе образа Ubuntu.

resource "openstack_blockstorage_volume_v3" "root" {
  name              = "dataops-root"
  description       = "Boot volume for dataops Kubernetes node"
  size              = 30
  image_id          = var.image_id
  availability_zone = var.availability_zone

  lifecycle {
    prevent_destroy = true
  }
}

# Виртуальная машина OpenStack.

resource "openstack_compute_instance_v2" "k8s" {
  name              = "dataops-k8s"
  flavor_id         = var.flavor_id
  key_pair          = var.key_pair
  availability_zone = var.availability_zone

  security_groups = [
    var.security_group
  ]

  network {
    name = var.network_name
  }

  # Загружаемся с созданного Cinder Volume.

  block_device {
    uuid                  = openstack_blockstorage_volume_v3.root.id
    source_type           = "volume"
    destination_type      = "volume"
    boot_index            = 0
    delete_on_termination = false
  }

  metadata = {
    project    = "dataops"
    managed_by = "terraform"
  }

  lifecycle {
    prevent_destroy = true
  }
}