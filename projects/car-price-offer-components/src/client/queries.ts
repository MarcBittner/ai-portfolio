import { gql } from "@apollo/client";

export const CATALOG = gql`
  query Catalog {
    vehicles { id name trim msrp }
    areas { id name }
    programs { id name memberSaving color }
    dealers { id name miles }
  }
`;

export const MARKET = gql`
  query Market($vehicleId: ID!, $areaId: ID!, $programId: ID!, $delayMs: Int) {
    market(vehicleId: $vehicleId, areaId: $areaId, programId: $programId, delayMs: $delayMs) {
      sales median low high
      vehicle { id name trim msrp }
      area { id name }
      program { id name memberSaving color }
      bins { from to count }
      offers { id dealer miles price memberPrice rating underMsrp published }
    }
  }
`;

export const PUBLISH = gql`
  mutation Publish($vehicleId: ID!, $areaId: ID!, $dealerId: ID!, $price: Int!) {
    publishOffer(vehicleId: $vehicleId, areaId: $areaId, dealerId: $dealerId, price: $price)
  }
`;
