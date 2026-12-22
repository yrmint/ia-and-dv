output "instance_id" {
  value = openstack_compute_instance_v2.k8s.id
}

output "root_volume_id" {
  value = openstack_blockstorage_volume_v3.root.id
}

output "instance_name" {
  value = openstack_compute_instance_v2.k8s.name
}