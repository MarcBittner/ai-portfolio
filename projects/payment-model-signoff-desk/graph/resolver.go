// Package graph is the GraphQL contract between the screens and the plan store.
package graph

import "signoffdesk/store"

type Resolver struct{ Store *store.Store }
