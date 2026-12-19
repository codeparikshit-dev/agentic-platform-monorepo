package main

import (
	"context"
	"fmt"
	"log"
	"os"
	"strings"
	"time"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/apimachinery/pkg/types"
	"k8s.io/client-go/dynamic"
	"k8s.io/client-go/kubernetes"
	"k8s.io/client-go/rest"
)

var gvr = schema.GroupVersionResource{Group: "platform.parikshit.dev", Version: "v1alpha1", Resource: "agentworkloads"}

const image = "docker.io/library/busybox:1.36.1"

func main() {
	namespace := os.Getenv("WATCH_NAMESPACE")
	if namespace == "" {
		log.Fatal("WATCH_NAMESPACE required")
	}
	config, err := rest.InClusterConfig()
	if err != nil {
		log.Fatal(err)
	}
	kube, err := kubernetes.NewForConfig(config)
	if err != nil {
		log.Fatal(err)
	}
	dyn, err := dynamic.NewForConfig(config)
	if err != nil {
		log.Fatal(err)
	}
	log.Printf("reconciling namespace %s every second", namespace)
	for {
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		items, err := dyn.Resource(gvr).Namespace(namespace).List(ctx, metav1.ListOptions{})
		if err != nil {
			log.Printf("list failed: %v", err)
		} else {
			for i := range items.Items {
				if err := reconcile(ctx, kube, dyn, namespace, &items.Items[i]); err != nil {
					log.Printf("reconcile %s: %v", items.Items[i].GetName(), err)
				}
			}
		}
		cancel()
		time.Sleep(time.Second)
	}
}

func reconcile(ctx context.Context, kube kubernetes.Interface, dyn dynamic.Interface, ns string, obj *unstructured.Unstructured) error {
	name := obj.GetName()
	tenant, _, _ := unstructured.NestedString(obj.Object, "spec", "tenant")
	requestedImage, _, _ := unstructured.NestedString(obj.Object, "spec", "image")
	replicas, _, _ := unstructured.NestedInt64(obj.Object, "spec", "replicas")
	nsObj, err := kube.CoreV1().Namespaces().Get(ctx, ns, metav1.GetOptions{})
	if err != nil {
		return err
	}
	allowedTenant := nsObj.Labels["platform.parikshit.dev/tenant"]
	if allowedTenant == "" || tenant != allowedTenant || requestedImage != image || replicas < 1 || replicas > 3 {
		if err := removeOwned(ctx, kube, ns, name, obj.GetUID()); err != nil {
			return err
		}
		return setStatus(ctx, dyn, ns, obj, "Rejected", 0)
	}
	current, err := kube.AppsV1().Deployments(ns).Get(ctx, name, metav1.GetOptions{})
	if apierrors.IsNotFound(err) {
		_, err = kube.AppsV1().Deployments(ns).Create(ctx, desired(ns, name, tenant, obj.GetUID(), int32(replicas)), metav1.CreateOptions{})
		if err != nil {
			return err
		}
		return setStatus(ctx, dyn, ns, obj, "Progressing", 0)
	}
	if err != nil {
		return err
	}
	if !owned(current, obj.GetUID()) {
		return setStatus(ctx, dyn, ns, obj, "Conflict", 0)
	}
	if drifted(current, int32(replicas)) {
		current.Spec.Replicas = pointer(int32(replicas))
		current.Spec.Template.Spec.Containers[0].Image = image
		current.Spec.Template.Spec.Containers[0].Command = []string{"sh", "-c", "sleep 3600"}
		_, err = kube.AppsV1().Deployments(ns).Update(ctx, current, metav1.UpdateOptions{})
		if err != nil {
			return err
		}
		return setStatus(ctx, dyn, ns, obj, "Progressing", current.Status.ReadyReplicas)
	}
	phase := "Progressing"
	if current.Status.ReadyReplicas == int32(replicas) {
		phase = "Ready"
	}
	return setStatus(ctx, dyn, ns, obj, phase, current.Status.ReadyReplicas)
}

func pointer(v int32) *int32    { return &v }
func boolPointer(v bool) *bool  { return &v }
func intPointer(v int64) *int64 { return &v }

func desired(ns, name, tenant string, uid types.UID, replicas int32) *appsv1.Deployment {
	labels := map[string]string{"platform.parikshit.dev/workload": name, "platform.parikshit.dev/tenant": tenant}
	controller := true
	return &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{Name: name, Namespace: ns, Labels: labels, OwnerReferences: []metav1.OwnerReference{{
			APIVersion: "platform.parikshit.dev/v1alpha1", Kind: "AgentWorkload", Name: name, UID: uid, Controller: &controller}}},
		Spec: appsv1.DeploymentSpec{Replicas: pointer(replicas), Selector: &metav1.LabelSelector{MatchLabels: map[string]string{"platform.parikshit.dev/workload": name}},
			Template: corev1.PodTemplateSpec{ObjectMeta: metav1.ObjectMeta{Labels: labels}, Spec: corev1.PodSpec{
				AutomountServiceAccountToken: boolPointer(false),
				SecurityContext:              &corev1.PodSecurityContext{RunAsNonRoot: boolPointer(true), RunAsUser: intPointer(65532)},
				Containers: []corev1.Container{{Name: "agent", Image: image, ImagePullPolicy: corev1.PullIfNotPresent,
					Command: []string{"sh", "-c", "sleep 3600"},
					SecurityContext: &corev1.SecurityContext{AllowPrivilegeEscalation: boolPointer(false), ReadOnlyRootFilesystem: boolPointer(true),
						Capabilities: &corev1.Capabilities{Drop: []corev1.Capability{"ALL"}}},
					Resources: corev1.ResourceRequirements{Requests: corev1.ResourceList{
						corev1.ResourceCPU: resource.MustParse("10m"), corev1.ResourceMemory: resource.MustParse("16Mi")},
						Limits: corev1.ResourceList{corev1.ResourceCPU: resource.MustParse("100m"), corev1.ResourceMemory: resource.MustParse("64Mi")}}}}}}}}
}

func owned(dep *appsv1.Deployment, uid types.UID) bool {
	for _, ref := range dep.OwnerReferences {
		if ref.UID == uid && ref.Kind == "AgentWorkload" {
			return true
		}
	}
	return false
}
func drifted(dep *appsv1.Deployment, replicas int32) bool {
	return dep.Spec.Replicas == nil || *dep.Spec.Replicas != replicas || len(dep.Spec.Template.Spec.Containers) != 1 ||
		dep.Spec.Template.Spec.Containers[0].Image != image ||
		strings.Join(dep.Spec.Template.Spec.Containers[0].Command, " ") != "sh -c sleep 3600"
}
func removeOwned(ctx context.Context, kube kubernetes.Interface, ns, name string, uid types.UID) error {
	dep, err := kube.AppsV1().Deployments(ns).Get(ctx, name, metav1.GetOptions{})
	if apierrors.IsNotFound(err) {
		return nil
	}
	if err != nil {
		return err
	}
	if !owned(dep, uid) {
		return nil
	}
	return kube.AppsV1().Deployments(ns).Delete(ctx, name, metav1.DeleteOptions{})
}
func setStatus(ctx context.Context, dyn dynamic.Interface, ns string, obj *unstructured.Unstructured, phase string, ready int32) error {
	oldPhase, _, _ := unstructured.NestedString(obj.Object, "status", "phase")
	oldReady, _, _ := unstructured.NestedInt64(obj.Object, "status", "readyReplicas")
	oldGen, _, _ := unstructured.NestedInt64(obj.Object, "status", "observedGeneration")
	if oldPhase == phase && oldReady == int64(ready) && oldGen == obj.GetGeneration() {
		return nil
	}
	copy := obj.DeepCopy()
	if err := unstructured.SetNestedField(copy.Object, phase, "status", "phase"); err != nil {
		return err
	}
	if err := unstructured.SetNestedField(copy.Object, int64(ready), "status", "readyReplicas"); err != nil {
		return err
	}
	if err := unstructured.SetNestedField(copy.Object, obj.GetGeneration(), "status", "observedGeneration"); err != nil {
		return err
	}
	_, err := dyn.Resource(gvr).Namespace(ns).UpdateStatus(ctx, copy, metav1.UpdateOptions{})
	if apierrors.IsConflict(err) {
		return nil
	}
	if err != nil {
		return fmt.Errorf("status: %w", err)
	}
	return nil
}
