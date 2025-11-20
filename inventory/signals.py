"""
Django signals for inventory management
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.exceptions import ValidationError
from .models import StockMovement, Product, Transaction


@receiver(post_save, sender=StockMovement)
def update_product_stock_on_movement(sender, instance, created, **kwargs):
    """
    Automatically update product stock when a stock movement is created
    """
    if created:
        product = instance.product
        
        # Update product quantity based on movement type
        if instance.movement_type in ['in', 'return']:
            product.quantity += instance.quantity
        elif instance.movement_type in ['out', 'adjustment', 'damage', 'expired']:
            product.quantity -= instance.quantity
        elif instance.movement_type == 'transfer':
            # For transfers, we might need to handle from/to locations
            # For now, we'll treat it as an out movement
            product.quantity -= instance.quantity
        
        # Ensure quantity doesn't go negative
        if product.quantity < 0:
            raise ValidationError(f'Stock movement would result in negative quantity for product {product.name}')
        
        # Save the product without triggering signals again
        Product.objects.filter(pk=product.pk).update(quantity=product.quantity)


@receiver(pre_save, sender=StockMovement)
def validate_stock_movement(sender, instance, **kwargs):
    """
    Validate stock movement before saving
    """
    if instance.pk is None:  # New instance
        if instance.movement_type in ['out', 'adjustment', 'damage', 'expired']:
            if instance.product.quantity < instance.quantity:
                raise ValidationError(
                    f'Insufficient stock for {instance.product.name}. '
                    f'Available: {instance.product.quantity}, Requested: {instance.quantity}'
                )


@receiver(post_save, sender=Product)
def create_initial_stock_movement(sender, instance, created, **kwargs):
    """
    Create initial stock movement when a product is created with initial quantity
    """
    if created and instance.quantity > 0:
        StockMovement.objects.create(
            tenant=instance.tenant,
            product=instance,
            movement_type='in',
            quantity=instance.quantity,
            unit_price=instance.cost_price,
            reference_type='initial_stock',
            notes='Initial stock for new product',
            created_by=instance.created_by
        )


@receiver(pre_save, sender=Product)
def validate_product_data(sender, instance, **kwargs):
    """
    Validate product data before saving
    """
    if instance.reorder_level > instance.max_stock_level:
        raise ValidationError('Reorder level cannot be greater than max stock level')
    
    if instance.cost_price > instance.price:
        # This is just a warning, not an error
        pass  # Could log a warning here
